#!/usr/bin/env python3
"""Communication artifact generator.

Single program that validates the USER CONFIG section and the PROTOCOL_SPEC data,
builds one immutable normalized model and emits the four generated VHDL packages,
host_memory_map.json and the Word/Excel ICD documents from that model. Outputs are
written to a sibling temporary directory, reopened and checked, and published to a
not yet existing PATH with a single rename.

Usage:
    python communication_artifact_generator.py --check
    python communication_artifact_generator.py --out generated --icd both
    python communication_artifact_generator.py --out demo_output --icd xlsx --demo

Exit codes:
    0: Success.
    2: Input or schema error.
    3: Model or limit error.
    4: Emitter, IO or dependency error.

Note:
    PY-013 exception granted by decision Q-0265: the USER CONFIG and DEMO
    section names (METADATA, SYSTEM_CONFIG, SERVICE_LIMITS, REGIONS, ALIASES,
    REGISTERS, REGISTER_GROUPS, DIAGNOSTIC_BINDINGS and their DEMO_ variants)
    follow the canonical types they instantiate; every other module constant
    and the exception classes keep the standard order.
"""

import argparse
import dataclasses
import datetime
import hashlib
import importlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

GENERATOR_VERSION = "1.0.0"  # version written into output headers (Metadata)
SCHEMA_VERSION = "1.0.0"  # host JSON schema_version (Metadata)

EXIT_OK = 0  # success (exit table)
EXIT_INPUT = 2  # input or schema error (exit table)
EXIT_MODEL = 3  # model or limit error (exit table)
EXIT_EMITTER = 4  # emitter, IO or dependency error (exit table)

USER_CONFIG_ROOT = "USER_CONFIG"  # error path root in normal mode
DEMO_CONFIG_ROOT = "DEMO_CONFIG"  # error path root in DEMO mode
CONFIG_SECTIONS = (  # mandatory USER CONFIG sections (USER CONFIG ve DEMO)
    "METADATA",
    "SYSTEM_CONFIG",
    "SERVICE_LIMITS",
    "REGIONS",
    "ALIASES",
    "REGISTERS",
    "REGISTER_GROUPS",
    "DIAGNOSTIC_BINDINGS",
)

ICD_CHOICES = ("xlsx", "docx", "both", "none")  # --icd values (CLI table)
ICD_DEFAULT = "both"  # default --icd value (CLI table)

RTL_DIR_NAME = "rtl"  # output tree: VHDL packages
HOST_DIR_NAME = "host"  # output tree: host JSON
ICD_DIR_NAME = "icd"  # output tree: Office ICD files
COMM_ADDRESS_CONFIG_PKG_FILE = "comm_address_config_pkg.vhd"  # output tree file
MEM_LAYOUT_PKG_FILE = "mem_layout_pkg.vhd"  # output tree file
RAM_ADDRESS_MAP_PKG_FILE = "ram_address_map_pkg.vhd"  # output tree file
REG_ADDRESS_MAP_PKG_FILE = "reg_address_map_pkg.vhd"  # output tree file
HOST_JSON_FILE = "host_memory_map.json"  # output tree file
XLSX_FILE = "Host_FPGA_ICD.xlsx"  # output tree file
DOCX_FILE = "Host_FPGA_ICD.docx"  # output tree file
STAGING_DIR_PREFIX = ".comm_artifacts_staging_"  # sibling temp dir (Yayinlama)

# Fixed V1 profile; any deviation is an input error (exit 2). Source:
# communication_artifact_generator.md, SYSTEM_CONFIG servis tavanlari ve surum.
FIXED_SYSTEM_PROFILE: dict[str, int] = {  # fixed V1 profile values
    "addr_width": 16,
    "comm_bytes_per_addr": 1,
    "algo_bytes_per_addr": 8,
    "telemetry_reg_base": 0xFC00,
    "reg_map_size_bytes": 0x0400,
}
# telemetry_reg_base + reg_map_size_bytes must equal this 17-bit boundary
# (adresleme_ve_namespace_mimarisi.md, Sabit telemetry penceresi).
TELEMETRY_REG_END_EXCLUSIVE = 0x10000  # 17-bit window end (Sabit pencere)
ADDRESS_SPACE_BYTES = 65536  # C_ADDRESS_SPACE_BYTES (COMM_ADDRESS_CONFIG_PKG)
# Capacity of the 16-bit wire LENGTH field; upper bound of every service limit.
MAX_WIRE_LENGTH = 65535  # 16-bit LENGTH capacity (Statik dogrulama)
RAM_WORD_BYTES = 8  # 64-bit RAM word size (RAM yerlesimi)
PROTOCOL_VERSION_PART_MAX = 255  # version part range 0..255 (SYSTEM_CONFIG)

ACCESS_VALUES = ("RO", "RW", "WO")  # allowed access values (Izinli degerler)
SHAPE_VALUES = ("FULL_CELL_ONLY",)  # V1 shapes (Izinli degerler)
READ_EFFECT_VALUES = ("NORMAL", "CLEAR")  # allowed read effects (Izinli degerler)
WRITE_EFFECT_VALUES = ("NORMAL", "COMMAND", "W1C")  # allowed write effects
COMMIT_DOMAIN_VALUES = ("NONE", "MODE", "DESCRIPTOR")  # allowed commit domains
ROLE_VALUES = (  # allowed roles (Izinli degerler)
    "ORDINARY",
    "MODE",
    "DIAG_CONTROL",
    "PROTOCOL_VERSION",
    "DESCRIPTOR",
    "ERROR_STATUS",
    "DIAG_COUNTER",
)
ROLE_REQUIRED_DOMAIN: dict[str, str] = {  # role -> mandatory commit domain
    "MODE": "MODE",
    "DESCRIPTOR": "DESCRIPTOR",
}
FIXED_WIDTH_ROLES = ("MODE", "PROTOCOL_VERSION")  # 4-byte roles (size_bytes)
FIXED_ROLE_SIZE_BYTES = 4  # mandatory width of the 4-byte roles
ZERO_RESET_ROLES = ("MODE", "DESCRIPTOR")  # roles with mandatory reset 0
PROTOCOL_VERSION_RESET = "PROTOCOL_VERSION"  # special reset text (reset row)
DESCRIPTOR_SLOT_COUNT = 8  # fixed descriptor slot count (Group expansion)
DESCRIPTOR_SIZE_BYTES = 8  # fixed descriptor slot width (Group expansion)
DESCRIPTOR_TABLE_BYTES = 64  # single descriptor table write size
FULL64_DIAG_BYTES = 64  # Full64 diagnostic GET_REG span
RESERVED_DIAG_MEMBER = "RESERVED_RAM_ACCESS"  # reserved diagnostic slot 7
STATUS_BIT_MAX = 7  # ERROR_STATUS bit range 0..7 (DIAGNOSTIC_BINDINGS)

# Example capacity thresholds (communication_artifact_generator.md, Paket, CRC
# ve ornek yardimcilari).
EXAMPLE_MIN_RAM_BYTES = 8  # RAM example ceiling minimum
EXAMPLE_MIN_ROLE_REG_BYTES = 4  # MODE/PROTOCOL_VERSION example minimum
NONZERO_OFFSET_MIN_ALIAS_BYTES = 16  # alias size for nonzero OFFSET example
NONZERO_OFFSET_EXAMPLE_OFFSET = 8  # OFFSET of the nonzero OFFSET example
# Byte order example of adresleme_ve_namespace_mimarisi.md (Byte duzeni).
EXAMPLE_RAM_WORD = 0x1122334455667788  # byte order example word
# Telemetry example RAM source of the DEMO set (USER CONFIG ve DEMO).
DEMO_TELEMETRY_RAM_OFFSET = 16  # DEMO telemetry RAM OFFSET
DEMO_TELEMETRY_RAM_LENGTH = 8  # DEMO telemetry RAM LENGTH
# DEMO reference frame values (crc_and_examples_spec.md, DEMO referans
# frameleri): GET_RAM and SET_RAM on DEMO_REGION/DEMO_ALIAS at OFFSET 16,
# GET_RAM LENGTH 8, SET_RAM LENGTH 16 with the payload below, MODE SET FREE.
DEMO_RAM_EXAMPLE_OFFSET = 16  # DEMO GET_RAM/SET_RAM OFFSET
DEMO_GET_RAM_EXAMPLE_LENGTH = 8  # DEMO GET_RAM LENGTH
DEMO_SET_RAM_EXAMPLE_PAYLOAD = bytes.fromhex(  # DEMO SET_RAM 16-byte payload
    "1122334455667788AABBCCDDEEFF0011"
)
DEMO_MODE_EXAMPLE_VALUE = 1  # DEMO MODE SET value (FREE)
# Normal mode MODE SET example value (WINDOWED).
MODE_EXAMPLE_VALUE = 0  # normal mode MODE SET value (WINDOWED)
# layout_state texts of DESCRIPTOR_SETUP_TEMPLATE.
LAYOUT_STATE_OK = "sağlanır"  # layout prerequisite met text
LAYOUT_STATE_FAIL = "sağlanmaz"  # layout prerequisite unmet text
# Text form of a not-applicable record; used by emitters and checks alike.
NOT_APPLICABLE_FORMAT = (  # not-applicable record format (Paket, CRC)
    "{text}: işlem {operation}; koşul {condition_name}; gerekli asgari değer "
    "{required_value}; etkin değer {effective_value}"
)

VHDL_ACCESS_LITERALS: dict[str, str] = {  # access -> VHDL t_reg_access literal
    "RO": "REG_RO",
    "RW": "REG_RW",
    "WO": "REG_WO",
}
VHDL_SHAPE_LITERALS: dict[str, str] = {  # shape -> VHDL t_reg_shape literal
    "FULL_CELL_ONLY": "FULL_CELL_ONLY",
}
VHDL_READ_EFFECT_LITERALS: dict[str, str] = {  # read effect -> VHDL literal
    "NORMAL": "READ_NORMAL",
    "CLEAR": "READ_CLEAR",
}
VHDL_WRITE_EFFECT_LITERALS: dict[str, str] = {  # write effect -> VHDL literal
    "NORMAL": "WRITE_NORMAL",
    "COMMAND": "WRITE_COMMAND",
    "W1C": "WRITE_W1C",
}
VHDL_COMMIT_DOMAIN_LITERALS: dict[str, str] = {  # domain -> VHDL literal
    "NONE": "COMMIT_NONE",
    "MODE": "COMMIT_MODE",
    "DESCRIPTOR": "COMMIT_DESCRIPTOR",
}
VHDL_REGION_ID_PREFIX = "REGION_ID_"  # t_region_id literal prefix
VHDL_ALIAS_ID_PREFIX = "ALIAS_ID_"  # t_alias_id literal prefix
VHDL_REG_ID_PREFIX = "REG_ID_"  # t_reg_id literal prefix

# VHDL basic identifier: letter first, letters/digits, single inner underscores.
VHDL_IDENTIFIER_PATTERN = re.compile("^[A-Za-z](?:_?[A-Za-z0-9])*$")  # name rule
# IEEE 1076-2008 reserved words, compared case-insensitively.
VHDL_RESERVED_WORDS = frozenset(  # IEEE 1076-2008 reserved words
    (
        "abs access after alias all and architecture array assert assume "
        "assume_guarantee attribute begin block body buffer bus case component "
        "configuration constant context cover default disconnect downto else "
        "elsif end entity exit fairness file for force function generate "
        "generic group guarded if impure in inertial inout is label library "
        "linkage literal loop map mod nand new next nor not null of on open or "
        "others out package parameter port postponed procedure process property "
        "protected pure range record register reject release rem report "
        "restrict restrict_guarantee return rol ror select sequence severity "
        "shared signal sla sll sra srl strong subtype then to transport type "
        "unaffected units until use variable vmode vprop vunit wait when while "
        "with xnor xor"
    ).split()
)

# Fixed wire protocol definition, kept in exactly one place; emitters never
# duplicate these literals (packet_and_command_spec.md, crc_and_examples_spec.md).
PROTOCOL_SPEC: dict[str, Any] = {  # fixed wire protocol definition
    "header": (0x41, 0x42, 0x43),
    "directions": {"HOST_TO_FPGA": 0x50, "FPGA_TO_HOST": 0x41},
    "commands": {
        "SET_RAM": 0x01,
        "GET_RAM": 0x02,
        "GET_REG": 0x03,
        "SET_REG": 0x04,
        "TELEMETRY": 0x05,
    },
    "commands_by_direction": {
        "HOST_TO_FPGA": ("SET_RAM", "GET_RAM", "GET_REG", "SET_REG"),
        "FPGA_TO_HOST": ("GET_RAM", "GET_REG", "TELEMETRY"),
    },
    "field_sizes": {
        "HEADER": 3,
        "DIRECTION": 1,
        "CMD": 1,
        "REGION": 1,
        "ALIAS": 1,
        "OFFSET": 2,
        "LENGTH": 2,
        "CRC": 2,
    },
    "frame_overhead_bytes": 13,
    "byte_order": "big",
    "reg_region_code": 0x00,
    "reg_alias_code": 0x00,
    "telemetry_region_code": 0x00,
    "telemetry_alias_code": 0x00,
    "telemetry_offset": 0x0000,
    "crc": {
        "name": "CRC-16/CCITT-FALSE",
        "poly": 0x1021,
        "init": 0xFFFF,
        "refin": False,
        "refout": False,
        "xorout": 0x0000,
        "check_input": b"123456789",
        "check_value": 0x29B1,
    },
    "uart": {
        "baud": 921600,
        "data_bits": 8,
        "parity": "NONE",
        "stop_bits": "1",
        "bit_order": "LSB_FIRST",
    },
    "uart_parity_values": ("NONE", "EVEN", "ODD"),
    "uart_stop_values": ("1", "1.5", "2"),
}

# Excel sheet order (excel_icd_template_spec.md, Belge, bolum ve sheet duzeni).
EXCEL_SHEET_NAMES = (  # Excel sheet order (excel template)
    "BASLANGIC",
    "PAKET",
    "KOMUTLAR",
    "RAM",
    "REGISTER",
    "BIT_ALANLARI",
    "TELEMETRY",
    "KAYNAKLAR",
    "DIAGNOSTIC",
    "ORNEKLER",
    "CRC",
    "KULLANIM",
)
# Word section order (word_icd_template_spec.md, Belge, bolum ve sheet duzeni).
WORD_SECTION_TITLES = (  # Word section order (word template)
    "Başlama: bağlantı ayarları ve ilk PROTOCOL_VERSION okuması",
    "Ortak frame ve byte sırası",
    "Komut, response, payload ve LENGTH tablosu",
    "CRC algoritması ve kapsamı",
    "RAM işlemleri ve ortak alias ve region tabloları",
    "Register kataloğu: field'lar, enum değerleri ve yan etkiler",
    "Telemetry profil kurma ve payload çözme",
    "Diagnostic okuma işlemleri",
    "Timeout, trafik ve yeniden deneme (retry) ile uyumluluk sınırlamaları",
    "Tam hex örnekleri: geçerli ve geçersiz vakalar",
    "Yayın kimliği, değişiklik notu ve ürün payload veri sözlüğünün durumu",
)
WORD_TIMEOUT_SECTION_INDEX = 8  # index of the timeout section
WORD_COVER_SUBTITLE = "Host–FPGA Haberleşme Arayüzü"  # Word cover subtitle
# Cover field labels; the Word footer reads the profile and map revision through
# the same labels so that the footer is bound to the model values.
COVER_LABEL_PROFILE = "Profil"  # cover/footer profile label
COVER_LABEL_MAP_REVISION = "Harita revizyonu"  # cover/footer revision label
WORD_PRIMARY_COLOR = "17324D"  # dark navy header color (templates)
WORD_SECONDARY_COLOR = "DCE6F1"  # light blue note color (templates)
WORD_WARNING_COLOR = "FFF2CC"  # light yellow warning color (templates)
DEMO_MARK = "ÜRETİM DIŞI / DEMO"  # DEMO output mark (--demo)

# Shared ICD/JSON wording templates, coded once (communication_artifact_generator.md,
# ICD uretimi, Ortak aciklama sablonu). Numeric values are bound from the model.
NO_BURST_RULES = (  # three no-burst traffic rules (ICD uretimi)
    (
        "Aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms "
        "bırakılır."
    ),
    (
        "Aralık kuralı sınıf başına uygulanır: farklı SET sınıfları arasında "
        "aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve "
        "SET_REG'den birer işlem gönderilebilir."
    ),
    (
        "Sınıf başına en çok bir bekleyen GET tutulur: aynı anda en çok bir "
        "GET_RAM ve bir GET_REG."
    ),
)
GET_REG_GUARANTEE_NOTE = (  # GET_REG guarantee note (ICD uretimi)
    "GET_REG garanti kapsamı notu: WINDOWED modunda (MODE=0) GET_REG desteklenir "
    "ve mevcut işlem sırası ve kabul koşullarıyla işlenir. GET_REG, sayılan "
    "SET_REG/SET_RAM/GET_RAM host servis hedefinin kapsamına girmez; GET_REG "
    "bulunan window'da bu hedef garanti edilmez ve koşullu kalır. Bu not zorunlu "
    "trafik kurallarından ayrıdır."
)
FORBIDDEN_USAGE_PHRASES = (  # phrases rejected by usage checks
    "GET_REG yasaktır",
    "GET_REG gönderilemez",
    "profil ihlali",
    "dördüncü zorunlu",
    "koşulsuz garanti",
)
RESET_START_TEMPLATE = (  # common reset start template (ICD uretimi)
    "Ortak reset sonrasında bütün desteklenen profillerde MODE {mode_reset_hex} "
    "(WINDOWED) değerinde başlar; descriptor tablosunun tüm bitleri "
    "{descriptor_reset_hex} olur ve bütün descriptor'lar disabled başlar."
)
TELEMETRY_REOPEN_TEXT = (  # telemetry reopen rules (ICD uretimi)
    "Telemetry periyodu FREE boyunca ilerler; mode değişikliği periyodun fazını "
    "sıfırlamaz. Telemetry, izinli FREE→WINDOWED geçişinin cihaz tarafından "
    "gözlenmesinden sonraki ilk periyodik fırsatta yeniden açılır; gözlemle aynı "
    "clock kenarındaki veya daha önceki fırsatlar kullanılmaz. SET gönderimi bu "
    "gözlemin yerine geçmez. Fırsatın zamanı ilk frame'in o anda teslim "
    "edileceğini garanti etmez."
)
DESCRIPTOR_SETUP_TEMPLATE = (  # 64-byte setup prerequisites (ICD uretimi)
    "64 byte'lık descriptor kurulumu ve tam aktif geri okuma için "
    "max_set_reg_bytes >= 64 (etkin değer: {max_set_reg_bytes}) ve "
    "max_get_reg_bytes >= 64 (etkin değer: {max_get_reg_bytes}) gerekir. Etkin "
    "descriptor yerleşimi hole içermeyen tek 64 byte'lık span olmalıdır (base "
    "{base_hex}, stride {stride}, size {size_bytes}: {layout_state}). Bu "
    "önkoşullardan biri sağlanmazsa başarılı tam akış vaat edilmez."
)
UNCERTAIN_RECOVERY_TEXTS = (  # UNCERTAIN recovery template (ICD uretimi)
    (
        "WINDOWED modunda GET_RAM duplicate nedeniyle reddedilen istek geçerli "
        "yanıt üretmez; host bu reddi timeout veya kayıptan ayırt edemediği için "
        "sınıf UNCERTAIN sayılır."
    ),
    (
        "Ortak FPGA reseti, kuyruğa alınmış işlemleri ve bunlara ait sahipliklerin "
        "kapatılması için bekleyen yükümlülükleri sonlandırır."
    ),
    (
        "Host veya bridge'de kalan reset öncesi byte'ların, tam veya kısmi "
        "yanıtların ve decoder'ın aday paket başlığı ve eşleştirme kalıntılarının, "
        "gecikmeyle ulaşan eski veri dahil, yeni işlemlere taşınması ayrıca "
        "dışlanmalıdır."
    ),
    (
        "Ortak reset tamamlanıp bu dışlama sınırı sağlanmadan yeni GET, yeni "
        "bekleyen istek ve yanıt eşleştirmesi açılmaz."
    ),
    (
        "CRC ve yanıt alanlarının (CMD, REGION, ALIAS, OFFSET, LENGTH) "
        "doğrulanması ile sınıf başına tek bekleyen GET kuralı, reset öncesine ait "
        "eski geçerli bir yanıtı yeni isteğin yanıtından ayıramaz."
    ),
    (
        "Bu sürümde resetsiz garantili çıkış, toparlanma için yeni hat komutu veya "
        "register ve sayısal timeout değeri yoktur."
    ),
)
GENERAL_BEHAVIOR_TEXTS = (  # no ACK, delayed effect, no timeout texts
    "SET işlemleri için ACK üretilmez.",
    "Bir yazmanın etkisi gecikmeli görünebilir.",
    "Bu sürümde belirli bir timeout garantisi ve sayısal timeout değeri yoktur.",
)
REG_ADDRESSING_TEXT = (  # 00/00 REG addressing rule (host_usage)
    "GET_REG ve SET_REG isteklerinde REGION=00 ve ALIAS=00 zorunludur; OFFSET "
    "register'ın native adresidir."
)
PROFILE_MATCH_WARNING = (  # config_hash match warning (Metadata)
    "Bu ICD ve host_memory_map.json yalnız aynı config_hash ile üretilmiş "
    "firmware paketiyle birlikte kullanılmalıdır; register haritası build "
    "kimliğini kanıtlamaz."
)
OPAQUE_PAYLOAD_TEXT = (  # opaque 64-bit RAM payload text (ICD uretimi)
    "opaque 64-bit bit pattern; bu üretim profilinde ürün veri sözlüğü "
    "tanımlanmaz, RAM ham big-endian 64-bit bitpattern olarak taşınır; birim/tip "
    "atanmaz"
)
# RAM word and word_count meaning; no unit or double format is invented for
# unknown payload semantics (source_of_truth_ve_artifact_uretimi.md, Uretim ve
# bagimlilik sirasi: "birim veya double formati uydurulmaz"). Shared by the
# Office ICD content and the JSON host_usage section.
RAM_WORD_TYPE_TEXT = (  # RAM word type text (opaque-64)
    "RAM taşıma birimi big-endian 64-bit word'dür; word_count verinin double, "
    "fixed-point veya int türünü belirlemez; bu tür veya birim uydurulmaz."
)
WHOLE_CELL_VALUE_TEXT = (  # empty-field cell text (Field modeli)
    "Değer cell'in tamamıdır; field tanımı yoktur."
)
SET_RESPONSE_TEXT = "Cevap: Yok (ACK üretilmez)"  # SET card answer (no ACK)
SET_NOTE_TEXT = "SET'in gönderilmesi etkinleştiğinin onayı değildir"  # SET note
NOT_APPLICABLE_TEXT = "bu profilde uygulanamaz"  # not-applicable record mark
DESCRIPTOR_LAYOUT_CONDITION_NAME = "descriptor yerleşim önkoşulu"  # condition
FULL64_LAYOUT_CONDITION_NAME = "Full64 diagnostic yerleşim önkoşulu"  # condition


class GeneratorError(Exception):
    """Base error of the generator carrying an exit code and a config path.

    Implements: SUB-GEN-025

    Attributes:
        exit_code: Process exit code of the error class.
        config_path: Config or output path the error refers to.
        reason: Human readable cause of the error.
    """

    exit_code: int = EXIT_EMITTER

    def __init__(self, config_path: str, reason: str) -> None:
        """Store the config path and reason and build the error message.

        Implements: SUB-GEN-025

        The exception message is ``f"{config_path}: {reason}"``.

        Args:
            config_path: Dotted config path such as
                ``USER_CONFIG.REGIONS[0].code`` or the affected output path.
            reason: Cause of the failure.
        """
        super().__init__(f"{config_path}: {reason}")
        self.config_path = config_path
        self.reason = reason


class InputError(GeneratorError):
    """Input, schema or static production gate rejection (exit 2)."""

    exit_code = EXIT_INPUT


class ModelError(GeneratorError):
    """Derived model or limit rejection (exit 3)."""

    exit_code = EXIT_MODEL


class EmitterError(GeneratorError):
    """Emitter, reopen, content, IO or dependency failure (exit 4)."""

    exit_code = EXIT_EMITTER


# =============================================================================
# Canonical types
#
# The USER CONFIG and DEMO sections are written with these frozen dataclasses,
# so the types are defined before them. Enum pairs, field lists and member
# lists are tuples because frozen=True does not protect mutable members
# (communication_artifact_generator.md, Canonical tipler).
# =============================================================================


@dataclass(frozen=True)
class RegionDef:
    """Canonical RAM region definition.

    Implements: GEN-R001

    Attributes:
        name: VHDL identifier of the region.
        code: Single printable ASCII wire code (0x21..0x7E).
    """

    name: str
    code: str


@dataclass(frozen=True)
class AliasDef:
    """Canonical RAM alias definition without any parameter dictionary.

    Implements: GEN-R001, SUB-GEN-039

    Attributes:
        name: VHDL identifier of the alias.
        code: Single printable ASCII wire code (0x21..0x7E).
        word_count: Positive number of 64-bit words.
    """

    name: str
    code: str
    word_count: int


@dataclass(frozen=True)
class FieldDef:
    """Canonical register field definition; enum pairs are kept as tuples.

    Implements: GEN-R001

    Attributes:
        name: Field name, unique within the cell.
        lsb: Bit number in the numeric cell value.
        width: Field width in bits.
        description: Field description.
        enum_values: ``(value, label)`` pairs.
        enum_closed: True if values outside ``enum_values`` are rejected.
        reserved: True for reserved bits (read 0, write ignored, no enum).
    """

    name: str
    lsb: int
    width: int
    description: str = ""
    enum_values: tuple[tuple[int, str], ...] = ()
    enum_closed: bool = False
    reserved: bool = False


@dataclass(frozen=True)
class RegDef:
    """Canonical direct register cell definition.

    Implements: GEN-R001

    Attributes:
        name: VHDL identifier of the cell.
        address: Native REG byte address.
        size_bytes: Cell width in bytes.
        access: RO, RW or WO.
        description: Cell description.
        reset: Unsigned integer reset or the text ``PROTOCOL_VERSION``.
        role: Cell role.
        read_shape: Read shape; only FULL_CELL_ONLY in V1.
        write_shape: Write shape; only FULL_CELL_ONLY in V1.
        read_effect: NORMAL or CLEAR.
        write_effect: NORMAL, COMMAND or W1C.
        commit_domain: NONE, MODE or DESCRIPTOR.
        fields: Field definitions as a tuple.
    """

    name: str
    address: int
    size_bytes: int
    access: str
    description: str = ""
    reset: int | str = 0
    role: str = "ORDINARY"
    read_shape: str = "FULL_CELL_ONLY"
    write_shape: str = "FULL_CELL_ONLY"
    read_effect: str = "NORMAL"
    write_effect: str = "NORMAL"
    commit_domain: str = "NONE"
    fields: tuple[FieldDef, ...] = ()


@dataclass(frozen=True)
class RegGroupDef:
    """Canonical register group definition expanded into RegDef members.

    Implements: GEN-R001

    Attributes:
        name: Group name; prefix of ``count`` branch member names.
        base_address: Native address of member 0.
        stride_bytes: Address distance of consecutive members.
        size_bytes: Width of every member in bytes.
        access: RO, RW or WO of every member.
        count: Member count of the ``count`` branch, otherwise None.
        member_names: Member names of the ``member_names`` branch.
        member_descriptions: Optional per-member descriptions.
        description: Common member description.
        reset: Member reset value.
        role: Member role.
        read_shape: Member read shape.
        write_shape: Member write shape.
        read_effect: Member read effect.
        write_effect: Member write effect.
        commit_domain: Member commit domain.
        fields: Field definitions copied unchanged into every member.
    """

    name: str
    base_address: int
    stride_bytes: int
    size_bytes: int
    access: str
    count: int | None = None
    member_names: tuple[str, ...] = ()
    member_descriptions: tuple[str, ...] = ()
    description: str = ""
    reset: int | str = 0
    role: str = "ORDINARY"
    read_shape: str = "FULL_CELL_ONLY"
    write_shape: str = "FULL_CELL_ONLY"
    read_effect: str = "NORMAL"
    write_effect: str = "NORMAL"
    commit_domain: str = "NONE"
    fields: tuple[FieldDef, ...] = ()


@dataclass(frozen=True)
class DiagnosticBindingDef:
    """Canonical binding of a DIAG_COUNTER member to an event and status bit.

    Implements: GEN-R001

    Attributes:
        member_name: Name in the single DIAG_COUNTER group's member_names.
        event: Event name; None for RESERVED_RAM_ACCESS.
        status_bit: ERROR_STATUS bit 0..7; None for RESERVED_RAM_ACCESS.
        source_description: Description of the event source.
    """

    member_name: str
    event: str | None = None
    status_bit: int | None = None
    source_description: str = ""


# =============================================================================
# USER CONFIG
#
# Editable product input of the generator and the single place where product
# values are entered; every generated output is derived from it.
# Source: architecture/01_GENERATOR/communication_artifact_generator.md
# (USER CONFIG ve DEMO). Codes, versions and names are never assigned, filled
# or derived by the program; dataclass fields with a canonical default may be
# omitted and take that default.
#
# Step note (repair step S1): the eight sections are separate module-level
# names because the test runner applies its overrides to these names in the
# generator module namespace; this is a test interface requirement, not a
# baseline rule. select_config reads the names at run time, so a rebound name
# is the effective section. METADATA, SYSTEM_CONFIG and SERVICE_LIMITS are
# plain mappings keyed by the baseline names; the basis is that the tests
# change them by keyword merging, which is indirect evidence and not a source
# rule. The other five sections are tuples of the canonical types.
# =============================================================================

# UK-02 record values, see
# architecture/00_GENEL_MIMARI/source_of_truth_ve_artifact_uretimi.md#metadata.
METADATA: dict[str, Any] = {  # product metadata, UK-02 (Metadata)
    "protocol_version": (2, 0, 0),
    "map_revision": "HABM-MAP-2026-11-01",
    "profile_name": "HABM_100MHZ_921600_8N1",
}
# Fixed V1 profile (addr_width .. reg_map_size_bytes) and the editable
# telemetry payload ceiling (compile-time default 512).
SYSTEM_CONFIG: dict[str, Any] = {  # fixed V1 profile + payload ceiling
    "addr_width": 16,
    "comm_bytes_per_addr": 1,
    "algo_bytes_per_addr": 8,
    "telemetry_reg_base": 0xFC00,
    "reg_map_size_bytes": 0x0400,
    "max_telemetry_payload_bytes": 512,
}
# Host service ceilings; compile-time default 512 bytes each.
SERVICE_LIMITS: dict[str, Any] = {  # four host service ceilings (bytes)
    "max_set_ram_bytes": 512,
    "max_get_ram_bytes": 512,
    "max_set_reg_bytes": 512,
    "max_get_reg_bytes": 512,
}
# Production region catalogue (ram_interface_spec.md, decision Q-0122).
REGIONS: tuple[RegionDef, ...] = (  # RAM regions (ram_interface_spec, Q-0122)
    RegionDef(name="REGION_0", code="X"),
    RegionDef(name="REGION_1", code="Y"),
    RegionDef(name="REGION_2", code="Z"),
)
# Production alias catalogue; word_count values are the UK-11 profile
# (ram_interface_spec.md). The declaration order fixes equal-size placement.
ALIASES: tuple[AliasDef, ...] = (  # RAM aliases, UK-11 word_count
    AliasDef(name="DATA_01", code="1", word_count=16),
    AliasDef(name="DATA_02", code="2", word_count=3),
    AliasDef(name="DATA_03", code="3", word_count=10),
    AliasDef(name="BLK_A", code="A", word_count=12),
    AliasDef(name="BLK_B", code="B", word_count=12),
    AliasDef(name="BLK_C", code="C", word_count=12),
    AliasDef(name="BLK_D", code="D", word_count=12),
    AliasDef(name="FLAGS", code="F", word_count=1),
)
# Concrete REG catalogue, editable default profile (Concrete REG katalogu).
REGISTERS: tuple[RegDef, ...] = (  # direct REG cells (Concrete REG katalogu)
    RegDef(
        name="MODE",
        address=0x0000,
        size_bytes=4,
        access="RW",
        description="Telemetry çalışma modu; GET etkin modu döndürür.",
        reset=0,
        role="MODE",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="MODE",
        fields=(
            FieldDef(
                name="MODE_VALUE",
                lsb=0,
                width=32,
                description="0: WINDOWED, 1: FREE; diğer değerler reddedilir.",
                enum_values=((0, "WINDOWED"), (1, "FREE")),
                enum_closed=True,
            ),
        ),
    ),
    RegDef(
        name="DIAG_CONTROL",
        address=0x0004,
        size_bytes=4,
        access="WO",
        description="Snapshot-and-clear komutu; kalıcı saklama alanı yoktur.",
        reset=0,
        role="DIAG_CONTROL",
        read_effect="NORMAL",
        write_effect="COMMAND",
        commit_domain="NONE",
        fields=(
            FieldDef(
                name="SNAPSHOT_CLEAR",
                lsb=0,
                width=1,
                description="1: snapshot-and-clear; 0: etkisiz.",
            ),
            FieldDef(
                name="RESERVED_31_1",
                lsb=1,
                width=31,
                description="Reserved; yazılan değer yok sayılır.",
                reserved=True,
            ),
        ),
    ),
    RegDef(
        name="PROTOCOL_VERSION",
        address=0x0008,
        size_bytes=4,
        access="RO",
        description="Protokol sürümü; yayın sürümünden türetilir.",
        reset="PROTOCOL_VERSION",
        role="PROTOCOL_VERSION",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="NONE",
        fields=(
            FieldDef(
                name="MAJOR",
                lsb=24,
                width=8,
                description="Protokol sürümünün MAJOR parçası.",
            ),
            FieldDef(
                name="MINOR",
                lsb=16,
                width=8,
                description="Protokol sürümünün MINOR parçası.",
            ),
            FieldDef(
                name="PATCH",
                lsb=8,
                width=8,
                description="Protokol sürümünün PATCH parçası.",
            ),
            FieldDef(
                name="RESERVED_7_0",
                lsb=0,
                width=8,
                description="Reserved; 0 okunur.",
                reserved=True,
            ),
        ),
    ),
    RegDef(
        name="ERROR_STATUS",
        address=0x0200,
        size_bytes=4,
        access="RO",
        description="Sticky hata grupları; okunduğunda temizlenir.",
        reset=0,
        role="ERROR_STATUS",
        read_effect="CLEAR",
        write_effect="NORMAL",
        commit_domain="NONE",
        fields=(
            FieldDef(
                name="RX_LINK_ERROR",
                lsb=0,
                width=1,
                description="UART parity/framing hatası veya RX FIFO taşması.",
            ),
            FieldDef(
                name="RX_REQUEST_REJECT",
                lsb=1,
                width=1,
                description="CMD, yön, kimlik, adres, access veya boyut reddi.",
            ),
            FieldDef(
                name="RX_FRAME_ERROR",
                lsb=2,
                width=1,
                description="RX CRC hatası veya byte'lar arası timeout.",
            ),
            FieldDef(
                name="GET_RAM_GUARD_REJECT",
                lsb=3,
                width=1,
                description="GET_RAM tekrarı (duplicate).",
            ),
            FieldDef(
                name="REG_WRITE_REJECT",
                lsb=4,
                width=1,
                description="MODE veya descriptor içeriğinin reddi.",
            ),
            FieldDef(
                name="TELEMETRY_ERROR",
                lsb=5,
                width=1,
                description="Bütçe aşımı, kaçırılan fırsat, timeout, kaynak.",
            ),
            FieldDef(
                name="TX_ERROR",
                lsb=6,
                width=1,
                description="Tip, uzunluk, reverse-map veya iç paket hatası.",
            ),
            FieldDef(
                name="INTERNAL_FAULT",
                lsb=7,
                width=1,
                description="Olağan akışta oluşmaması gereken iç ihlal.",
            ),
            FieldDef(
                name="RESERVED_31_8",
                lsb=8,
                width=24,
                description="Reserved; 0 okunur.",
                reserved=True,
            ),
        ),
    ),
)
# Descriptor and diagnostic register groups of the default profile (Concrete
# REG katalogu; DIAG_COUNTER uses the member_names branch).
REGISTER_GROUPS: tuple[RegGroupDef, ...] = (  # DESC and diagnostic groups
    RegGroupDef(
        name="DESC",
        base_address=0x0100,
        stride_bytes=8,
        size_bytes=8,
        access="RW",
        count=8,
        description="Telemetry descriptor slotu.",
        reset=0,
        role="DESCRIPTOR",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="DESCRIPTOR",
        fields=(
            FieldDef(
                name="RESERVED_63_57",
                lsb=57,
                width=7,
                description="Reserved; GET'te 0, SET'te yok sayılır.",
                reserved=True,
            ),
            FieldDef(
                name="ENABLE",
                lsb=56,
                width=1,
                description="1: enabled, 0: disabled.",
            ),
            FieldDef(
                name="RESERVED_55_48",
                lsb=48,
                width=8,
                description="Reserved; GET'te 0, SET'te yok sayılır.",
                reserved=True,
            ),
            FieldDef(
                name="SOURCE",
                lsb=32,
                width=16,
                description="Telemetry kaynak adresi.",
            ),
            FieldDef(
                name="LENGTH",
                lsb=16,
                width=16,
                description="Kaynaktan okunacak byte sayısı.",
            ),
            FieldDef(
                name="RESERVED_15_0",
                lsb=0,
                width=16,
                description="Reserved; GET'te 0, SET'te yok sayılır.",
                reserved=True,
            ),
        ),
    ),
    RegGroupDef(
        name="DIAGNOSTIC_SNAPSHOT",
        base_address=0x0300,
        stride_bytes=4,
        size_bytes=4,
        access="RO",
        count=None,
        member_names=(
            "UART_PARITY_ERROR_COUNT",
            "UART_FRAMING_ERROR_COUNT",
            "RX_FIFO_OVERFLOW_COUNT",
            "DIRECTION_ERROR_COUNT",
            "CMD_ERROR_COUNT",
            "REGION_ERROR_COUNT",
            "ALIAS_ERROR_COUNT",
            "RESERVED_RAM_ACCESS",
            "REG_ACCESS_ERROR_COUNT",
            "OFFSET_ERROR_COUNT",
            "LENGTH_ERROR_COUNT",
            "CRC_ERROR_COUNT",
            "TIMEOUT_ERROR_COUNT",
            "GET_RAM_DUPLICATE_COUNT",
            "TELEM_SOURCE_ERROR_COUNT",
            "REG_SET_SEMANTIC_REJECT_COUNT",
            "TELEM_DESCRIPTOR_INVALID_COUNT",
            "TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT",
            "TELEM_CFG_OVER_BUDGET_COUNT",
            "TELEM_TIMEOUT_COUNT",
            "TX_MESSAGE_TYPE_ERROR_COUNT",
            "TX_REVERSE_MAP_ERROR_COUNT",
            "TX_LENGTH_ERROR_COUNT",
            "TX_INTERNAL_PACKET_ERROR_COUNT",
            "INTERNAL_FAULT_COUNT",
            "TELEM_MISSED_COUNT",
        ),
        description="Diagnostic snapshot slotu (DIAG_CONTROL ile alınır).",
        reset=0,
        role="DIAG_COUNTER",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="NONE",
        fields=(
            FieldDef(
                name="VALUE",
                lsb=0,
                width=32,
                description="Snapshot değeri; reserved slotta 0.",
            ),
        ),
    ),
)
# Event -> slot -> ERROR_STATUS bit bindings of the default profile
# (register_interface_spec.md, Diagnostic sayaclari ve snapshot).
DIAGNOSTIC_BINDINGS: tuple[DiagnosticBindingDef, ...] = (  # event->slot->bit
    DiagnosticBindingDef(
        member_name="UART_PARITY_ERROR_COUNT",
        event="UART_PARITY_ERROR",
        status_bit=0,
        source_description="UART parity hatası.",
    ),
    DiagnosticBindingDef(
        member_name="UART_FRAMING_ERROR_COUNT",
        event="UART_FRAMING_ERROR",
        status_bit=0,
        source_description="UART framing hatası.",
    ),
    DiagnosticBindingDef(
        member_name="RX_FIFO_OVERFLOW_COUNT",
        event="RX_FIFO_OVERFLOW",
        status_bit=0,
        source_description="RX FIFO taşması.",
    ),
    DiagnosticBindingDef(
        member_name="DIRECTION_ERROR_COUNT",
        event="DIRECTION_ERROR",
        status_bit=1,
        source_description="Geçersiz DIRECTION nedeniyle ret.",
    ),
    DiagnosticBindingDef(
        member_name="CMD_ERROR_COUNT",
        event="CMD_ERROR",
        status_bit=1,
        source_description="Desteklenmeyen CMD nedeniyle ret.",
    ),
    DiagnosticBindingDef(
        member_name="REGION_ERROR_COUNT",
        event="REGION_ERROR",
        status_bit=1,
        source_description="Bilinmeyen REGION kodu nedeniyle ret.",
    ),
    DiagnosticBindingDef(
        member_name="ALIAS_ERROR_COUNT",
        event="ALIAS_ERROR",
        status_bit=1,
        source_description="Bilinmeyen ALIAS kodu nedeniyle ret.",
    ),
    DiagnosticBindingDef(
        member_name="RESERVED_RAM_ACCESS",
        event=None,
        status_bit=None,
        source_description="Reserved cell; bağlı sayaç olayı yoktur.",
    ),
    DiagnosticBindingDef(
        member_name="REG_ACCESS_ERROR_COUNT",
        event="REG_ACCESS_ERROR",
        status_bit=1,
        source_description="REG adres, cell veya access reddi.",
    ),
    DiagnosticBindingDef(
        member_name="OFFSET_ERROR_COUNT",
        event="OFFSET_ERROR",
        status_bit=1,
        source_description="OFFSET hizalama veya aralık reddi.",
    ),
    DiagnosticBindingDef(
        member_name="LENGTH_ERROR_COUNT",
        event="LENGTH_ERROR",
        status_bit=1,
        source_description="LENGTH sıfır, hizasız veya tavan üstü.",
    ),
    DiagnosticBindingDef(
        member_name="CRC_ERROR_COUNT",
        event="CRC_ERROR",
        status_bit=2,
        source_description="RX CRC hatası.",
    ),
    DiagnosticBindingDef(
        member_name="TIMEOUT_ERROR_COUNT",
        event="TIMEOUT_ERROR",
        status_bit=2,
        source_description="RX byte'lar arası timeout.",
    ),
    DiagnosticBindingDef(
        member_name="GET_RAM_DUPLICATE_COUNT",
        event="GET_RAM_DUPLICATE",
        status_bit=3,
        source_description="GET_RAM tekrarı (duplicate) reddi.",
    ),
    DiagnosticBindingDef(
        member_name="TELEM_SOURCE_ERROR_COUNT",
        event="TELEM_SOURCE_ERROR",
        status_bit=5,
        source_description="Telemetry kaynak veya Engine erişim hatası.",
    ),
    DiagnosticBindingDef(
        member_name="REG_SET_SEMANTIC_REJECT_COUNT",
        event="REG_SET_SEMANTIC_REJECT",
        status_bit=4,
        source_description="MODE içeriğinin semantik reddi.",
    ),
    DiagnosticBindingDef(
        member_name="TELEM_DESCRIPTOR_INVALID_COUNT",
        event="TELEM_DESCRIPTOR_INVALID",
        status_bit=4,
        source_description="Descriptor başına geçersizlik reddi.",
    ),
    DiagnosticBindingDef(
        member_name="TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT",
        event="TELEM_DESCRIPTOR_TOTAL_OVERFLOW",
        status_bit=4,
        source_description="Descriptor LENGTH toplamı taşması.",
    ),
    DiagnosticBindingDef(
        member_name="TELEM_CFG_OVER_BUDGET_COUNT",
        event="TELEM_CFG_OVER_BUDGET",
        status_bit=5,
        source_description="Profil statik zamanlama sınırına sığmıyor.",
    ),
    DiagnosticBindingDef(
        member_name="TELEM_TIMEOUT_COUNT",
        event="TELEM_TIMEOUT",
        status_bit=5,
        source_description="Telemetry yürütme veya gönderim deadline'ı.",
    ),
    DiagnosticBindingDef(
        member_name="TX_MESSAGE_TYPE_ERROR_COUNT",
        event="TX_MESSAGE_TYPE_ERROR",
        status_bit=6,
        source_description="TX desteklenmeyen iç mesaj tipi.",
    ),
    DiagnosticBindingDef(
        member_name="TX_REVERSE_MAP_ERROR_COUNT",
        event="TX_REVERSE_MAP_ERROR",
        status_bit=6,
        source_description="GET_RAM yanıtında reverse-map hatası.",
    ),
    DiagnosticBindingDef(
        member_name="TX_LENGTH_ERROR_COUNT",
        event="TX_LENGTH_ERROR",
        status_bit=6,
        source_description="TX LENGTH hatası.",
    ),
    DiagnosticBindingDef(
        member_name="TX_INTERNAL_PACKET_ERROR_COUNT",
        event="TX_INTERNAL_PACKET_ERROR",
        status_bit=6,
        source_description="TX iç paket hatası.",
    ),
    DiagnosticBindingDef(
        member_name="INTERNAL_FAULT_COUNT",
        event="INTERNAL_FAULT",
        status_bit=7,
        source_description="İç sözleşme ihlali.",
    ),
    DiagnosticBindingDef(
        member_name="TELEM_MISSED_COUNT",
        event="TELEM_MISSED",
        status_bit=5,
        source_description="Hazırlanmış telemetry fırsatı kaçırıldı.",
    ),
)
# =============================================================================
# END OF USER CONFIG
# =============================================================================

# Fixed DEMO model set (USER CONFIG ve DEMO, decision Q-0123). --demo replaces
# the whole USER CONFIG with these eight names; normal mode never reads them
# and they are never merged with USER CONFIG values. The DEMO_ names are
# interface names set by the repair plan (step S1) so that the DEMO validation
# path is reachable by name; they are not a baseline rule. Their types equal
# those of the corresponding USER CONFIG sections.
DEMO_METADATA: dict[str, Any] = {  # DEMO metadata, sentinel 0.0.0 (Q-0123)
    "protocol_version": (0, 0, 0),
    "map_revision": "DEMO",
    "profile_name": "DEMO",
}
DEMO_SYSTEM_CONFIG: dict[str, Any] = {  # DEMO fixed 0xFC00/0x0400 profile
    "addr_width": 16,
    "comm_bytes_per_addr": 1,
    "algo_bytes_per_addr": 8,
    "telemetry_reg_base": 0xFC00,
    "reg_map_size_bytes": 0x0400,
    "max_telemetry_payload_bytes": 512,
}
DEMO_SERVICE_LIMITS: dict[str, Any] = {  # DEMO ceilings, 512 defaults
    "max_set_ram_bytes": 512,
    "max_get_ram_bytes": 512,
    "max_set_reg_bytes": 512,
    "max_get_reg_bytes": 512,
}
DEMO_REGIONS: tuple[RegionDef, ...] = (  # DEMO region X (Q-0123)
    RegionDef(name="DEMO_REGION", code="X"),
)
DEMO_ALIASES: tuple[AliasDef, ...] = (  # DEMO alias A, 4 words (Q-0123)
    AliasDef(name="DEMO_ALIAS", code="A", word_count=4),
)
DEMO_REGISTERS: tuple[RegDef, ...] = (  # DEMO REG cells (USER CONFIG ve DEMO)
    RegDef(
        name="MODE",
        address=0x0000,
        size_bytes=4,
        access="RW",
        reset=0,
        role="MODE",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="MODE",
        fields=(
            FieldDef(
                name="MODE_VALUE",
                lsb=0,
                width=32,
                enum_values=((0, "WINDOWED"), (1, "FREE")),
                enum_closed=True,
            ),
        ),
    ),
    RegDef(
        name="DIAG_CONTROL",
        address=0x0004,
        size_bytes=4,
        access="WO",
        reset=0,
        role="DIAG_CONTROL",
        read_effect="NORMAL",
        write_effect="COMMAND",
        commit_domain="NONE",
        fields=(
            FieldDef(name="SNAPSHOT_CLEAR", lsb=0, width=1),
            FieldDef(name="RESERVED_31_1", lsb=1, width=31, reserved=True),
        ),
    ),
    RegDef(
        name="PROTOCOL_VERSION",
        address=0x0008,
        size_bytes=4,
        access="RO",
        reset="PROTOCOL_VERSION",
        role="PROTOCOL_VERSION",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="NONE",
        fields=(
            FieldDef(name="MAJOR", lsb=24, width=8),
            FieldDef(name="MINOR", lsb=16, width=8),
            FieldDef(name="PATCH", lsb=8, width=8),
            FieldDef(name="RESERVED_7_0", lsb=0, width=8, reserved=True),
        ),
    ),
    RegDef(
        name="ERROR_STATUS",
        address=0x0200,
        size_bytes=4,
        access="RO",
        reset=0,
        role="ERROR_STATUS",
        read_effect="CLEAR",
        write_effect="NORMAL",
        commit_domain="NONE",
        fields=(
            FieldDef(name="RX_LINK_ERROR", lsb=0, width=1),
            FieldDef(name="RX_REQUEST_REJECT", lsb=1, width=1),
            FieldDef(name="RX_FRAME_ERROR", lsb=2, width=1),
            FieldDef(name="GET_RAM_GUARD_REJECT", lsb=3, width=1),
            FieldDef(name="REG_WRITE_REJECT", lsb=4, width=1),
            FieldDef(name="TELEMETRY_ERROR", lsb=5, width=1),
            FieldDef(name="TX_ERROR", lsb=6, width=1),
            FieldDef(name="INTERNAL_FAULT", lsb=7, width=1),
            FieldDef(name="RESERVED_31_8", lsb=8, width=24, reserved=True),
        ),
    ),
)
DEMO_REGISTER_GROUPS: tuple[RegGroupDef, ...] = (  # DEMO DESC/diag groups
    RegGroupDef(
        name="DESC",
        base_address=0x0100,
        stride_bytes=8,
        size_bytes=8,
        access="RW",
        count=8,
        reset=0,
        role="DESCRIPTOR",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="DESCRIPTOR",
        fields=(
            FieldDef(name="RESERVED_63_57", lsb=57, width=7, reserved=True),
            FieldDef(name="ENABLE", lsb=56, width=1),
            FieldDef(name="RESERVED_55_48", lsb=48, width=8, reserved=True),
            FieldDef(name="SOURCE", lsb=32, width=16),
            FieldDef(name="LENGTH", lsb=16, width=16),
            FieldDef(name="RESERVED_15_0", lsb=0, width=16, reserved=True),
        ),
    ),
    RegGroupDef(
        name="DIAGNOSTIC_SNAPSHOT",
        base_address=0x0300,
        stride_bytes=4,
        size_bytes=4,
        access="RO",
        count=None,
        member_names=(
            "UART_PARITY_ERROR_COUNT",
            "UART_FRAMING_ERROR_COUNT",
            "RX_FIFO_OVERFLOW_COUNT",
            "DIRECTION_ERROR_COUNT",
            "CMD_ERROR_COUNT",
            "REGION_ERROR_COUNT",
            "ALIAS_ERROR_COUNT",
            "RESERVED_RAM_ACCESS",
            "REG_ACCESS_ERROR_COUNT",
            "OFFSET_ERROR_COUNT",
            "LENGTH_ERROR_COUNT",
            "CRC_ERROR_COUNT",
            "TIMEOUT_ERROR_COUNT",
            "GET_RAM_DUPLICATE_COUNT",
            "TELEM_SOURCE_ERROR_COUNT",
            "REG_SET_SEMANTIC_REJECT_COUNT",
            "TELEM_DESCRIPTOR_INVALID_COUNT",
            "TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT",
            "TELEM_CFG_OVER_BUDGET_COUNT",
            "TELEM_TIMEOUT_COUNT",
            "TX_MESSAGE_TYPE_ERROR_COUNT",
            "TX_REVERSE_MAP_ERROR_COUNT",
            "TX_LENGTH_ERROR_COUNT",
            "TX_INTERNAL_PACKET_ERROR_COUNT",
            "INTERNAL_FAULT_COUNT",
            "TELEM_MISSED_COUNT",
        ),
        reset=0,
        role="DIAG_COUNTER",
        read_effect="NORMAL",
        write_effect="NORMAL",
        commit_domain="NONE",
        fields=(FieldDef(name="VALUE", lsb=0, width=32),),
    ),
)
DEMO_DIAGNOSTIC_BINDINGS: tuple[DiagnosticBindingDef, ...] = (  # DEMO bindings (Q-0123)
    DiagnosticBindingDef(
        member_name="UART_PARITY_ERROR_COUNT",
        event="UART_PARITY_ERROR",
        status_bit=0,
    ),
    DiagnosticBindingDef(
        member_name="UART_FRAMING_ERROR_COUNT",
        event="UART_FRAMING_ERROR",
        status_bit=0,
    ),
    DiagnosticBindingDef(
        member_name="RX_FIFO_OVERFLOW_COUNT",
        event="RX_FIFO_OVERFLOW",
        status_bit=0,
    ),
    DiagnosticBindingDef(
        member_name="DIRECTION_ERROR_COUNT",
        event="DIRECTION_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="CMD_ERROR_COUNT",
        event="CMD_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="REGION_ERROR_COUNT",
        event="REGION_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="ALIAS_ERROR_COUNT",
        event="ALIAS_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="REG_ACCESS_ERROR_COUNT",
        event="REG_ACCESS_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="OFFSET_ERROR_COUNT",
        event="OFFSET_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="LENGTH_ERROR_COUNT",
        event="LENGTH_ERROR",
        status_bit=1,
    ),
    DiagnosticBindingDef(
        member_name="CRC_ERROR_COUNT",
        event="CRC_ERROR",
        status_bit=2,
    ),
    DiagnosticBindingDef(
        member_name="TIMEOUT_ERROR_COUNT",
        event="TIMEOUT_ERROR",
        status_bit=2,
    ),
    DiagnosticBindingDef(
        member_name="GET_RAM_DUPLICATE_COUNT",
        event="GET_RAM_DUPLICATE",
        status_bit=3,
    ),
    DiagnosticBindingDef(
        member_name="TELEM_SOURCE_ERROR_COUNT",
        event="TELEM_SOURCE_ERROR",
        status_bit=5,
    ),
    DiagnosticBindingDef(
        member_name="REG_SET_SEMANTIC_REJECT_COUNT",
        event="REG_SET_SEMANTIC_REJECT",
        status_bit=4,
    ),
    DiagnosticBindingDef(
        member_name="TELEM_DESCRIPTOR_INVALID_COUNT",
        event="TELEM_DESCRIPTOR_INVALID",
        status_bit=4,
    ),
    DiagnosticBindingDef(
        member_name="TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT",
        event="TELEM_DESCRIPTOR_TOTAL_OVERFLOW",
        status_bit=4,
    ),
    DiagnosticBindingDef(
        member_name="TELEM_CFG_OVER_BUDGET_COUNT",
        event="TELEM_CFG_OVER_BUDGET",
        status_bit=5,
    ),
    DiagnosticBindingDef(
        member_name="TELEM_TIMEOUT_COUNT",
        event="TELEM_TIMEOUT",
        status_bit=5,
    ),
    DiagnosticBindingDef(
        member_name="TX_MESSAGE_TYPE_ERROR_COUNT",
        event="TX_MESSAGE_TYPE_ERROR",
        status_bit=6,
    ),
    DiagnosticBindingDef(
        member_name="TX_REVERSE_MAP_ERROR_COUNT",
        event="TX_REVERSE_MAP_ERROR",
        status_bit=6,
    ),
    DiagnosticBindingDef(
        member_name="TX_LENGTH_ERROR_COUNT",
        event="TX_LENGTH_ERROR",
        status_bit=6,
    ),
    DiagnosticBindingDef(
        member_name="TX_INTERNAL_PACKET_ERROR_COUNT",
        event="TX_INTERNAL_PACKET_ERROR",
        status_bit=6,
    ),
    DiagnosticBindingDef(
        member_name="INTERNAL_FAULT_COUNT",
        event="INTERNAL_FAULT",
        status_bit=7,
    ),
    DiagnosticBindingDef(
        member_name="TELEM_MISSED_COUNT",
        event="TELEM_MISSED",
        status_bit=5,
    ),
)


@dataclass(frozen=True)
class Metadata:
    """Validated METADATA section.

    Attributes:
        protocol_version: ``(major, minor, patch)``, each 0..255.
        map_revision: Product map revision text.
        profile_name: Product profile name.
    """

    protocol_version: tuple[int, int, int]
    map_revision: str
    profile_name: str


@dataclass(frozen=True)
class SystemConfig:
    """Validated SYSTEM_CONFIG section.

    Attributes:
        addr_width: Address width (fixed 16).
        comm_bytes_per_addr: COMM bytes per address (fixed 1).
        algo_bytes_per_addr: ALGO bytes per address (fixed 8).
        telemetry_reg_base: Telemetry REG source base (fixed 0xFC00).
        reg_map_size_bytes: REG window size (fixed 0x0400).
        max_telemetry_payload_bytes: Editable telemetry payload ceiling.
    """

    addr_width: int
    comm_bytes_per_addr: int
    algo_bytes_per_addr: int
    telemetry_reg_base: int
    reg_map_size_bytes: int
    max_telemetry_payload_bytes: int


@dataclass(frozen=True)
class ServiceLimits:
    """Validated SERVICE_LIMITS section (four host service ceilings in bytes).

    Attributes:
        max_set_ram_bytes: SET_RAM ceiling.
        max_get_ram_bytes: GET_RAM ceiling.
        max_set_reg_bytes: SET_REG ceiling.
        max_get_reg_bytes: GET_REG ceiling.
    """

    max_set_ram_bytes: int
    max_get_ram_bytes: int
    max_set_reg_bytes: int
    max_get_reg_bytes: int


@dataclass(frozen=True)
class ConfigInput:
    """Effective config converted to canonical types.

    Attributes:
        demo: True when the DEMO set is the effective config.
        root: Error path root (``USER_CONFIG`` or ``DEMO_CONFIG``).
        metadata: METADATA section.
        system: SYSTEM_CONFIG section.
        service_limits: SERVICE_LIMITS section.
        regions: REGIONS in declaration order.
        aliases: ALIASES in declaration order.
        registers: Direct REGISTERS.
        register_groups: REGISTER_GROUPS.
        diagnostic_bindings: DIAGNOSTIC_BINDINGS.
    """

    demo: bool
    root: str
    metadata: Metadata
    system: SystemConfig
    service_limits: ServiceLimits
    regions: tuple[RegionDef, ...]
    aliases: tuple[AliasDef, ...]
    registers: tuple[RegDef, ...]
    register_groups: tuple[RegGroupDef, ...]
    diagnostic_bindings: tuple[DiagnosticBindingDef, ...]


@dataclass(frozen=True)
class ExpandedCell:
    """Register cell after group expansion with its origin.

    Attributes:
        reg: Cell definition.
        group_name: Name of the source group, None for a direct register.
        member_index: Member index inside the group, None for a direct register.
        config_path: Config path of the defining entry.
    """

    reg: RegDef
    group_name: str | None
    member_index: int | None
    config_path: str


@dataclass(frozen=True)
class RamRegionModel:
    """Normalized RAM region.

    Attributes:
        name: Region name.
        code: ASCII wire code.
        index: Declaration index.
        base_bytes: COMM byte base.
        base_words: ALGO word base.
    """

    name: str
    code: str
    index: int
    base_bytes: int
    base_words: int


@dataclass(frozen=True)
class RamAliasModel:
    """Normalized RAM alias.

    Attributes:
        name: Alias name.
        code: ASCII wire code.
        index: Declaration index.
        word_count: 64-bit word count.
        size_bytes: ``word_count * 8``.
        size_words: Size in ALGO words.
        offset_bytes: Byte offset inside every region.
        offset_words: Word offset inside every region.
    """

    name: str
    code: str
    index: int
    word_count: int
    size_bytes: int
    size_words: int
    offset_bytes: int
    offset_words: int


@dataclass(frozen=True)
class RamBlockModel:
    """Flat RAM block of one region and alias combination.

    Attributes:
        region_name: Region name.
        alias_name: Alias name.
        region_code: Region ASCII code.
        alias_code: Alias ASCII code.
        base: Final COMM byte base (RAM_BLOCK_BASE).
        size_bytes: Alias size in bytes.
        telemetry_source_base: Equal to ``base``.
        end_exclusive: ``base + size_bytes`` as an unbounded integer.
    """

    region_name: str
    alias_name: str
    region_code: str
    alias_code: str
    base: int
    size_bytes: int
    telemetry_source_base: int
    end_exclusive: int


@dataclass(frozen=True)
class RamLayout:
    """Computed RAM geometry.

    Attributes:
        regions: Region models in declaration order.
        aliases: Alias models in declaration order.
        ram_blocks: Blocks in region-major, alias declaration order.
        region_size_bytes: Size of one region.
        total_ram_size_bytes: ``region_count * region_size_bytes``.
    """

    regions: tuple[RamRegionModel, ...]
    aliases: tuple[RamAliasModel, ...]
    ram_blocks: tuple[RamBlockModel, ...]
    region_size_bytes: int
    total_ram_size_bytes: int


@dataclass(frozen=True)
class FieldModel:
    """Normalized field with derived msb and mask.

    Attributes:
        name: Field name.
        lsb: Least significant bit.
        width: Width in bits.
        msb: ``lsb + width - 1``.
        mask: ``((1 << width) - 1) << lsb``.
        description: Field description.
        reserved: True for reserved bits.
        enum_values: ``(value, label)`` pairs.
        enum_closed: True if values outside the enum are rejected.
    """

    name: str
    lsb: int
    width: int
    msb: int
    mask: int
    description: str
    reserved: bool
    enum_values: tuple[tuple[int, str], ...]
    enum_closed: bool


@dataclass(frozen=True)
class CellModel:
    """Normalized register cell of the registry.

    Attributes:
        name: Cell name.
        address: Native REG byte address.
        size_bytes: Width in bytes.
        width_bits: ``8 * size_bytes``.
        access: RO, RW or WO.
        role: Cell role.
        read_shape: Read shape.
        write_shape: Write shape.
        read_effect: Read effect.
        write_effect: Write effect.
        commit_domain: Commit domain.
        description: Cell description.
        reset: Numeric reset (VERSION_WORD for the PROTOCOL_VERSION text).
        reset_is_protocol_version: True if the reset came from the special text.
        fields: Normalized fields; empty for a whole-cell value.
        write_mask: Derived WRITE_MASK.
        reserved_mask: Derived RESERVED_MASK.
        readable: True for RO and RW.
        writable: True for RW and WO.
        telemetry_readable: ``readable and read_effect == "NORMAL"``.
        telemetry_source_addr: Telemetry source address or None.
        group_name: Source group name or None.
        member_index: Member index in the group or None.
    """

    name: str
    address: int
    size_bytes: int
    width_bits: int
    access: str
    role: str
    read_shape: str
    write_shape: str
    read_effect: str
    write_effect: str
    commit_domain: str
    description: str
    reset: int
    reset_is_protocol_version: bool
    fields: tuple[FieldModel, ...]
    write_mask: int
    reserved_mask: int
    readable: bool
    writable: bool
    telemetry_readable: bool
    telemetry_source_addr: int | None
    group_name: str | None
    member_index: int | None


@dataclass(frozen=True)
class DiagnosticModel:
    """Normalized diagnostic slot.

    Attributes:
        slot: Index in the DIAG_COUNTER member_names order.
        name: Member name.
        address: Native REG address of the slot cell.
        event: Bound event or None.
        status_bit: Bound ERROR_STATUS bit or None.
        source_description: Binding source description.
    """

    slot: int
    name: str
    address: int
    event: str | None
    status_bit: int | None
    source_description: str


@dataclass(frozen=True)
class DescriptorLayout:
    """Effective descriptor group layout.

    Attributes:
        base: Native address of slot 0.
        stride: Member stride in bytes.
        count: Slot count.
        size_bytes: Slot width in bytes.
        hole_free_64: True if base..base+64 is one hole-free full-cell span.
        fields: Normalized descriptor fields.
    """

    base: int
    stride: int
    count: int
    size_bytes: int
    hole_free_64: bool
    fields: tuple[FieldModel, ...]


@dataclass(frozen=True)
class DiagnosticLayout:
    """Effective DIAG_COUNTER group layout.

    Attributes:
        base: Native address of slot 0.
        stride: Member stride in bytes.
        size_bytes: Member width in bytes.
        count: Member count.
        full64_hole_free: True if base..base+64 is hole-free on cell bounds.
    """

    base: int
    stride: int
    size_bytes: int
    count: int
    full64_hole_free: bool


@dataclass(frozen=True)
class NormalizedModel:
    """Immutable normalized model shared by every emitter.

    Attributes:
        demo: True for the DEMO set.
        production: ``not demo``.
        metadata: Validated metadata.
        version_word: VERSION_WORD derived from protocol_version.
        system: Validated system config.
        telemetry_reg_end_exclusive: ``telemetry_reg_base + reg_map_size_bytes``.
        service_limits: Validated service limits.
        regions: RAM regions.
        aliases: RAM aliases.
        ram_blocks: Flat RAM blocks.
        region_size_bytes: Region size.
        total_ram_size_bytes: Total RAM size.
        cells: Registry sorted by address.
        diagnostics: Diagnostic slots.
        descriptor_layout: Descriptor layout.
        diagnostic_layout: Diagnostic layout.
        config_hash: SHA-256 hex identity of the effective config and spec.
        generator_version: GENERATOR_VERSION.
        schema_version: SCHEMA_VERSION.
    """

    demo: bool
    production: bool
    metadata: Metadata
    version_word: int
    system: SystemConfig
    telemetry_reg_end_exclusive: int
    service_limits: ServiceLimits
    regions: tuple[RamRegionModel, ...]
    aliases: tuple[RamAliasModel, ...]
    ram_blocks: tuple[RamBlockModel, ...]
    region_size_bytes: int
    total_ram_size_bytes: int
    cells: tuple[CellModel, ...]
    diagnostics: tuple[DiagnosticModel, ...]
    descriptor_layout: DescriptorLayout
    diagnostic_layout: DiagnosticLayout
    config_hash: str
    generator_version: str
    schema_version: str


@dataclass(frozen=True)
class NotApplicableInfo:
    """Content of a ``bu profilde uygulanamaz`` record.

    Attributes:
        operation: Operation name.
        condition_name: Ceiling or condition name.
        required_value: Required minimum value or span property.
        effective_value: Effective normalized model value(s).
    """

    operation: str
    condition_name: str
    required_value: str
    effective_value: str


@dataclass(frozen=True)
class ExampleRecord:
    """Example card content shared by the ICD emitters and checks.

    Attributes:
        example_id: Stable example identifier.
        operation: Operation name.
        purpose: Purpose text.
        user_choices: ``(choice, value)`` pairs.
        request: Full request frame, None when not applicable or FPGA-only.
        response: Full response or telemetry frame, None when not given.
        expected_effect: Expected response or effect text.
        warning: Warning text.
        not_applicable: Not-applicable record or None.
        negative: True for an intentionally invalid example.
        preconditions: Precondition text bound to the model; empty until
            ``build_examples`` fills it.
    """

    example_id: str
    operation: str
    purpose: str
    user_choices: tuple[tuple[str, str], ...]
    request: bytes | None
    response: bytes | None
    expected_effect: str
    warning: str
    not_applicable: NotApplicableInfo | None = None
    negative: bool = False
    preconditions: str = ""


@dataclass(frozen=True)
class IcdTable:
    """Format independent ICD table.

    Attributes:
        title: Table title.
        columns: Column headers.
        rows: Cell values; hex values are text.
    """

    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str | int, ...], ...]


@dataclass(frozen=True)
class IcdSection:
    """Format independent ICD section or sheet content.

    Attributes:
        key: Word section title or Excel sheet name.
        title: Visible heading.
        paragraphs: Paragraph texts in order.
        tables: Tables in order.
        example_ids: Example cards placed in this section.
    """

    key: str
    title: str
    paragraphs: tuple[str, ...]
    tables: tuple[IcdTable, ...]
    example_ids: tuple[str, ...]


@dataclass(frozen=True)
class IcdContent:
    """Normalized ICD content model used by both Office emitters.

    Attributes:
        production: False for DEMO content.
        title: Document title.
        cover_fields: ``(label, value)`` cover and metadata fields.
        change_note: Fixed-format release summary.
        word_sections: Sections in WORD_SECTION_TITLES order.
        excel_sheets: Sheets in EXCEL_SHEET_NAMES order.
        examples: Example records.
        usage_texts: Template texts that the content checks look for.
    """

    production: bool
    title: str
    cover_fields: tuple[tuple[str, str], ...]
    change_note: str
    word_sections: tuple[IcdSection, ...]
    excel_sheets: tuple[IcdSection, ...]
    examples: tuple[ExampleRecord, ...]
    usage_texts: tuple[str, ...]


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command line options.

    Implements: SUB-GEN-016

    Options: ``--check``, ``--out PATH``, ``--icd`` with ICD_CHOICES and default
    ICD_DEFAULT, ``--demo``. Argparse syntax errors end the process with
    EXIT_INPUT.

    Args:
        argv: Arguments without the program name; None uses ``sys.argv[1:]``.

    Returns:
        Namespace with ``check``, ``out`` (Path or None), ``icd`` and ``demo``.

    Raises:
        SystemExit: With EXIT_INPUT on an argparse syntax error; re-raised
            unchanged for ``--help``.
    """
    parser = argparse.ArgumentParser(
        prog="communication_artifact_generator.py",
        description=(
            "Validate USER CONFIG and generate the VHDL packages, the host JSON "
            "and the ICD documents."
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate the config and the model; never writes any file",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        metavar="PATH",
        help="new, not yet existing publication directory",
    )
    parser.add_argument(
        "--icd",
        choices=ICD_CHOICES,
        default=ICD_DEFAULT,
        help="Office ICD formats to generate",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use the fixed DEMO model set; outputs are marked non-production",
    )
    try:
        return parser.parse_args(argv)
    except SystemExit as exc:
        # argparse exits on syntax errors; map them explicitly to the input error
        # class (exit 2) and keep --help as a success.
        if exc.code not in (0, None):
            raise SystemExit(EXIT_INPUT) from exc
        raise


def select_config(demo: bool) -> Mapping[str, Any]:
    """Return the effective raw config, the USER CONFIG or the whole DEMO set.

    Implements: SUB-GEN-034, SUB-GEN-035, SUB-GEN-031

    The sections are read from the module-level names at call time, so a name
    rebound in the module namespace after import is the effective section.
    Normal mode reads the eight USER CONFIG names and never a DEMO_ name. Demo
    mode reads the eight DEMO_ names as a whole; no USER CONFIG value is merged
    and no value is filled. No Markdown or context file is read.

    Args:
        demo: True when ``--demo`` was given.

    Returns:
        Section name to section value mapping of the selected set.
    """
    # --demo replaces the whole USER CONFIG with the fixed DEMO set; the two sets
    # are never merged and no missing value is filled. Normal mode never reads a
    # DEMO_ name, and no Markdown or context file is parsed as config
    # (communication_artifact_generator.md, USER CONFIG ve DEMO). The module
    # globals are looked up here, at run time, not copied at import.
    if demo:
        return {
            "METADATA": DEMO_METADATA,
            "SYSTEM_CONFIG": DEMO_SYSTEM_CONFIG,
            "SERVICE_LIMITS": DEMO_SERVICE_LIMITS,
            "REGIONS": DEMO_REGIONS,
            "ALIASES": DEMO_ALIASES,
            "REGISTERS": DEMO_REGISTERS,
            "REGISTER_GROUPS": DEMO_REGISTER_GROUPS,
            "DIAGNOSTIC_BINDINGS": DEMO_DIAGNOSTIC_BINDINGS,
        }
    return {
        "METADATA": METADATA,
        "SYSTEM_CONFIG": SYSTEM_CONFIG,
        "SERVICE_LIMITS": SERVICE_LIMITS,
        "REGIONS": REGIONS,
        "ALIASES": ALIASES,
        "REGISTERS": REGISTERS,
        "REGISTER_GROUPS": REGISTER_GROUPS,
        "DIAGNOSTIC_BINDINGS": DIAGNOSTIC_BINDINGS,
    }


def parse_config(raw: Mapping[str, Any], demo: bool) -> ConfigInput:
    """Validate the raw config and convert it to canonical types.

    Implements: MOD-GEN-033, SUB-GEN-029, SUB-GEN-032

    Error path root is DEMO_CONFIG_ROOT in demo mode, else USER_CONFIG_ROOT.
    Exactly the CONFIG_SECTIONS must be present. Keys whose canonical field has
    a default may be omitted; other keys are mandatory; unknown keys are
    rejected. Codes, versions and names are never assigned or filled. Delegates
    to the ``_parse_*`` helpers and ``_validate_symbol_uniqueness``.

    Args:
        raw: Raw config returned by ``select_config``.
        demo: True for the DEMO set.

    Returns:
        The canonical ConfigInput.

    Raises:
        InputError: For every Girdi class rejection (empty region or alias list,
            invalid ASCII, duplicate code or name, size<=0, count/member_names
            branch errors, DIAG_COUNTER count branch, count<=0, bool or
            non-integer numbers, unsupported shape, effect, access, role or
            domain, forbidden combination, duplicate enum, negative address,
            fixed profile violation, limit range and DIAGNOSTIC_BINDINGS errors).
    """
    root = DEMO_CONFIG_ROOT if demo else USER_CONFIG_ROOT
    # Exactly the eight USER CONFIG sections are accepted; a missing or unknown
    # section is an input error (communication_artifact_generator.md, USER CONFIG
    # ve DEMO). The DEMO set replaces the whole config, so the error root follows
    # the selected set.
    sections = _require_mapping(raw, root, CONFIG_SECTIONS, ())
    metadata = _parse_metadata(sections["METADATA"], _config_path(root, "METADATA"))
    system = _parse_system_config(
        sections["SYSTEM_CONFIG"], _config_path(root, "SYSTEM_CONFIG")
    )
    service_limits = _parse_service_limits(
        sections["SERVICE_LIMITS"], _config_path(root, "SERVICE_LIMITS")
    )
    regions = _parse_regions(sections["REGIONS"], _config_path(root, "REGIONS"))
    aliases = _parse_aliases(sections["ALIASES"], _config_path(root, "ALIASES"))
    registers_path = _config_path(root, "REGISTERS")
    register_items = _require_sequence(sections["REGISTERS"], registers_path)
    registers = tuple(
        _parse_register(item, _config_path(registers_path, index))
        for index, item in enumerate(register_items)
    )
    groups_path = _config_path(root, "REGISTER_GROUPS")
    group_items = _require_sequence(sections["REGISTER_GROUPS"], groups_path)
    register_groups = tuple(
        _parse_register_group(item, _config_path(groups_path, index))
        for index, item in enumerate(group_items)
    )
    diagnostic_bindings = _parse_diagnostic_bindings(
        sections["DIAGNOSTIC_BINDINGS"],
        _config_path(root, "DIAGNOSTIC_BINDINGS"),
        register_groups,
    )
    config = ConfigInput(
        demo=demo,
        root=root,
        metadata=metadata,
        system=system,
        service_limits=service_limits,
        regions=regions,
        aliases=aliases,
        registers=registers,
        register_groups=register_groups,
        diagnostic_bindings=diagnostic_bindings,
    )
    # VHDL symbols must be unique without case distinction across the parsed
    # sections (adresleme_ve_namespace_mimarisi.md, RAM yapilandirmasi ve yerlesim).
    _validate_symbol_uniqueness(config)
    return config


def expand_register_groups(
    registers: tuple[RegDef, ...],
    groups: tuple[RegGroupDef, ...],
    root: str,
) -> tuple[ExpandedCell, ...]:
    """Expand register groups into RegDef members and append direct registers.

    Implements: SUB-GEN-060

    ``count`` branch names are ``f"{group.name}_{i}"`` for i in 0..count-1;
    the ``member_names`` branch keeps the given names in order. Member i has
    address ``base_address + i * stride_bytes`` and copies access, size_bytes,
    reset, role, shapes, effects, commit_domain and the unchanged fields tuple
    of the group; its description is ``member_descriptions[i]`` when given,
    otherwise the group description. Branch validity is checked earlier.

    Args:
        registers: Direct register definitions.
        groups: Register group definitions.
        root: Config path root used for ``ExpandedCell.config_path``.

    Returns:
        Direct cells followed by expanded members in group order.
    """
    cells: list[ExpandedCell] = []
    for index, reg in enumerate(registers):
        cells.append(
            ExpandedCell(
                reg=reg,
                group_name=None,
                member_index=None,
                config_path=_config_path(root, "REGISTERS", index),
            )
        )
    for group_index, group in enumerate(groups):
        group_path = _config_path(root, "REGISTER_GROUPS", group_index)
        # Group expansion: the count branch derives <name>_<i> for i in
        # 0..count-1, the member_names branch keeps the given names in order.
        # Branch validity is checked earlier by _parse_register_group.
        if group.count is not None:
            names = tuple(f"{group.name}_{i}" for i in range(group.count))
        else:
            names = group.member_names
        for member_index, member_name in enumerate(names):
            if group.member_descriptions:
                description = group.member_descriptions[member_index]
            else:
                description = group.description
            # Member address is base_address + i * stride_bytes; every member takes
            # the group access and size_bytes and the unchanged FieldDef tuple
            # (communication_artifact_generator.md, Group expansion, Uye adresi).
            member = RegDef(
                name=member_name,
                address=group.base_address + member_index * group.stride_bytes,
                size_bytes=group.size_bytes,
                access=group.access,
                description=description,
                reset=group.reset,
                role=group.role,
                read_shape=group.read_shape,
                write_shape=group.write_shape,
                read_effect=group.read_effect,
                write_effect=group.write_effect,
                commit_domain=group.commit_domain,
                fields=group.fields,
            )
            cells.append(
                ExpandedCell(
                    reg=member,
                    group_name=group.name,
                    member_index=member_index,
                    config_path=group_path,
                )
            )
    return tuple(cells)


def compute_ram_layout(config: ConfigInput) -> RamLayout:
    """Compute the RAM geometry from REGIONS and ALIASES.

    Implements: SUB-GEN-072, SYS-INT-007, SYS-GEN-003

    Aliases are placed by the key ``(-size_bytes, original_index)`` from
    cursor 0 with ``size = word_count * 8``; ``region_size`` is the final
    cursor; region i has base ``i * region_size``; block base is
    ``region_base + alias_offset`` and ``telemetry_source_base = base``; word
    values are byte values ``// 8``. Placement is independent of the codes.
    Physical RAM capacity is not checked here (integration item).

    Args:
        config: Validated config.

    Returns:
        The RAM layout with blocks in region-major, alias declaration order.

    Raises:
        ModelError: If the total RAM end exceeds ``telemetry_reg_base``
            (source window collision).
    """
    word_bytes = config.system.algo_bytes_per_addr
    # Placement key (-size_bytes, original_index): larger aliases first, equal
    # sizes keep declaration order; wire codes take no part in placement
    # (communication_artifact_generator.md, RAM yerlesimi, step 1).
    alias_sizes = [alias.word_count * RAM_WORD_BYTES for alias in config.aliases]
    placement_order = sorted(
        range(len(alias_sizes)), key=lambda index: (-alias_sizes[index], index)
    )
    # Cursor placement from 0 without padding: every size is a multiple of 8, so
    # every offset and the region size stay 8-byte aligned (RAM yerlesimi, step 2).
    offsets: dict[int, int] = {}
    cursor = 0
    for index in placement_order:
        offsets[index] = cursor
        cursor += alias_sizes[index]
    region_size = cursor
    aliases = tuple(
        RamAliasModel(
            name=alias.name,
            code=alias.code,
            index=index,
            word_count=alias.word_count,
            size_bytes=alias_sizes[index],
            size_words=alias_sizes[index] // word_bytes,
            offset_bytes=offsets[index],
            offset_words=offsets[index] // word_bytes,
        )
        for index, alias in enumerate(config.aliases)
    )
    # Regions are contiguous in config order; the base of region i is i times
    # the region size
    # (adresleme_ve_namespace_mimarisi.md, RAM yapilandirmasi ve yerlesim).
    regions = tuple(
        RamRegionModel(
            name=region.name,
            code=region.code,
            index=index,
            base_bytes=index * region_size,
            base_words=index * region_size // word_bytes,
        )
        for index, region in enumerate(config.regions)
    )
    total_size = len(regions) * region_size
    # The whole RAM must end at or below the telemetry REG source base so that no
    # RAM block collides with the REG window (RAM yerlesimi, step 6). The real
    # physical RAM capacity is an integration item and is not checked here.
    if total_size > config.system.telemetry_reg_base:
        raise ModelError(
            _config_path(config.root, "ALIASES"),
            f"total RAM size {total_size} exceeds telemetry_reg_base "
            f"{config.system.telemetry_reg_base:#06x}",
        )
    # Flat blocks carry the final COMM byte base; a RAM telemetry source address
    # is its native COMM address, so telemetry_source_base = base. end_exclusive
    # is an unbounded Python int (communication_artifact_generator.md, Model
    # olusturma, Flat ram_blocks).
    blocks = tuple(
        RamBlockModel(
            region_name=region.name,
            alias_name=alias.name,
            region_code=region.code,
            alias_code=alias.code,
            base=region.base_bytes + alias.offset_bytes,
            size_bytes=alias.size_bytes,
            telemetry_source_base=region.base_bytes + alias.offset_bytes,
            end_exclusive=region.base_bytes + alias.offset_bytes + alias.size_bytes,
        )
        for region in regions
        for alias in aliases
    )
    return RamLayout(
        regions=regions,
        aliases=aliases,
        ram_blocks=blocks,
        region_size_bytes=region_size,
        total_ram_size_bytes=total_size,
    )


def derive_cell_masks(
    access: str, size_bytes: int, fields: tuple[FieldDef, ...]
) -> tuple[int, int]:
    """Derive WRITE_MASK and RESERVED_MASK of one cell by the field model.

    Implements: SUB-GEN-064

    Field mask is ``((1 << width) - 1) << lsb``. RESERVED_MASK is the union of
    reserved field masks (0 when fields are empty). WRITE_MASK is 0 for RO;
    for RW and WO it is ``(1 << (8 * size_bytes)) - 1`` when fields are empty,
    otherwise the union of non-reserved field masks.

    Args:
        access: RO, RW or WO.
        size_bytes: Cell width in bytes.
        fields: Fields of the expanded cell.

    Returns:
        ``(write_mask, reserved_mask)``.
    """
    reserved_mask = 0
    defined_mask = 0
    for field in fields:
        # Field model: mask = ((1 << width) - 1) << lsb, lsb being the bit number
        # of the numeric cell value (communication_artifact_generator.md, Field
        # modeli).
        field_mask = ((1 << field.width) - 1) << field.lsb
        if field.reserved:
            reserved_mask |= field_mask
        else:
            defined_mask |= field_mask
    # WRITE_MASK is 0 for RO; for RW and WO an empty field list means the whole
    # cell W = 8 * size_bytes is one defined, non-reserved value, otherwise it is
    # the union of the defined non-reserved fields (Field modeli, WRITE_MASK).
    if access == "RO":
        write_mask = 0
    elif not fields:
        write_mask = (1 << (8 * size_bytes)) - 1
    else:
        write_mask = defined_mask
    return write_mask, reserved_mask


def build_registry(
    cells: tuple[ExpandedCell, ...], system: SystemConfig, version_word: int
) -> tuple[CellModel, ...]:
    """Build the normalized registry from the expanded cells.

    Implements: SUB-GEN-069, SUB-GEN-064, SUB-GEN-067, SUB-GEN-068

    Each cell gets FieldModel entries (msb, mask, enum semantics, reserved
    fields without enum), masks from ``derive_cell_masks``, the numeric reset
    (``version_word`` for the PROTOCOL_VERSION text), readable/writable,
    ``telemetry_readable = readable and read_effect == "NORMAL"`` and
    ``telemetry_source_addr = telemetry_reg_base + address`` or None. Empty
    fields stay empty (whole-cell value); no synthetic field is created.

    Args:
        cells: Expanded cells that passed validation.
        system: Validated system config.
        version_word: VERSION_WORD of the effective metadata.

    Returns:
        Cell models sorted by address.
    """
    models: list[CellModel] = []
    for cell in cells:
        reg = cell.reg
        field_models: list[FieldModel] = []
        for field in reg.fields:
            # Field model: the msb is lsb plus width minus one and the mask is
            # width ones shifted left by lsb.
            # A reserved field carries no enum (reads 0, write ignored); a closed
            # enum keeps its semantic rejection, an open enum is only a label
            # dictionary (communication_artifact_generator.md, Field modeli).
            field_models.append(
                FieldModel(
                    name=field.name,
                    lsb=field.lsb,
                    width=field.width,
                    msb=field.lsb + field.width - 1,
                    mask=((1 << field.width) - 1) << field.lsb,
                    description=field.description,
                    reserved=field.reserved,
                    enum_values=() if field.reserved else field.enum_values,
                    enum_closed=field.enum_closed and not field.reserved,
                )
            )
        # Masks are derived once here from the expanded access, size_bytes and
        # fields; an empty field list stays empty (whole-cell value, no synthetic
        # field) (Model olusturma, Registry).
        write_mask, reserved_mask = derive_cell_masks(
            reg.access, reg.size_bytes, reg.fields
        )
        # The PROTOCOL_VERSION reset text is replaced by VERSION_WORD derived from
        # the single protocol_version input (source_of_truth, Kaynak sahipligi).
        if isinstance(reg.reset, str):
            reset_value = version_word
            reset_is_protocol_version = True
        else:
            reset_value = reg.reset
            reset_is_protocol_version = False
        readable = reg.access in ("RO", "RW")
        writable = reg.access in ("RW", "WO")
        telemetry_readable = readable and reg.read_effect == "NORMAL"
        # Telemetry REG source address is telemetry_reg_base + native address;
        # cells that cannot be a telemetry source have no source address.
        source_addr = (
            system.telemetry_reg_base + reg.address if telemetry_readable else None
        )
        models.append(
            CellModel(
                name=reg.name,
                address=reg.address,
                size_bytes=reg.size_bytes,
                width_bits=8 * reg.size_bytes,
                access=reg.access,
                role=reg.role,
                read_shape=reg.read_shape,
                write_shape=reg.write_shape,
                read_effect=reg.read_effect,
                write_effect=reg.write_effect,
                commit_domain=reg.commit_domain,
                description=reg.description,
                reset=reset_value,
                reset_is_protocol_version=reset_is_protocol_version,
                fields=tuple(field_models),
                write_mask=write_mask,
                reserved_mask=reserved_mask,
                readable=readable,
                writable=writable,
                telemetry_readable=telemetry_readable,
                telemetry_source_addr=source_addr,
                group_name=cell.group_name,
                member_index=cell.member_index,
            )
        )
    return tuple(sorted(models, key=lambda item: item.address))


def build_diagnostics(
    config: ConfigInput, cells: tuple[CellModel, ...]
) -> tuple[DiagnosticModel, ...]:
    """Build one diagnostic slot per DIAG_COUNTER member.

    Implements: MOD-GEN-011, MOD-TXP-005

    Slots follow the member_names order of the single DIAG_COUNTER group; the
    address is the member cell address. Event, status_bit and
    source_description come from the member's binding; a missing
    RESERVED_RAM_ACCESS binding yields None event and status_bit.

    Args:
        config: Validated config.
        cells: Normalized registry.

    Returns:
        Diagnostic models ordered by slot.
    """
    # Slots follow the member order of the single DIAG_COUNTER group; the group
    # invariant is enforced earlier by _validate_group_roles (exit 3).
    group = next(g for g in config.register_groups if g.role == "DIAG_COUNTER")
    members = sorted(
        (cell for cell in cells if cell.group_name == group.name),
        key=lambda cell: cell.member_index or 0,
    )
    bindings = {binding.member_name: binding for binding in config.diagnostic_bindings}
    diagnostics: list[DiagnosticModel] = []
    for slot, cell in enumerate(members):
        # A missing RESERVED_RAM_ACCESS binding leaves event and status_bit None
        # (communication_artifact_generator.md, Model olusturma).
        binding = bindings.get(cell.name, DiagnosticBindingDef(member_name=cell.name))
        diagnostics.append(
            DiagnosticModel(
                slot=slot,
                name=cell.name,
                address=cell.address,
                event=binding.event,
                status_bit=binding.status_bit,
                source_description=binding.source_description,
            )
        )
    return tuple(diagnostics)


def compute_version_word(version: tuple[int, int, int]) -> int:
    """Derive VERSION_WORD from protocol_version.

    Implements: SYS-INT-008

    Args:
        version: ``(major, minor, patch)``, each 0..255.

    Returns:
        ``(major << 24) | (minor << 16) | (patch << 8)``.
    """
    major, minor, patch = version
    # VERSION_WORD places MAJOR in bits 31:24, MINOR in 23:16 and PATCH in 15:8;
    # bits 7:0 are the reserved field and stay 0 (PROTOCOL_VERSION cell fields;
    # see the Metadata section of source_of_truth_ve_artifact_uretimi.md, where
    # version 2.0.0 yields the word 0x02000000).
    return (major << 24) | (minor << 16) | (patch << 8)


def compute_config_hash(config: ConfigInput) -> str:
    """Compute the SHA-256 identity of the effective config and PROTOCOL_SPEC.

    Implements: MOD-GEN-039

    The input is a canonical JSON serialization (sorted keys, fixed separators,
    bytes as hex) of ``asdict(config)`` and PROTOCOL_SPEC. Paths, time
    and the Word cover date are not included.

    Args:
        config: Validated effective config.

    Returns:
        Lowercase hex SHA-256 digest.
    """
    # config_hash identifies the normalized effective config together with the
    # fixed protocol definition; absolute paths, wall-clock time and the Word cover
    # date are not part of the input (source_of_truth_ve_artifact_uretimi.md,
    # Metadata). Sorted keys and fixed separators make the serialization canonical
    # so that the same effective config always yields the same hash; bytes values
    # are rendered as lowercase hex.
    document = {"config": asdict(config), "protocol_spec": PROTOCOL_SPEC}
    canonical = json.dumps(
        document,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=bytes.hex,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_model(config: ConfigInput) -> NormalizedModel:
    """Run the model build steps and return the immutable normalized model.

    Implements: SUB-GEN-016, SUB-GEN-017

    Order: ``_validate_production_gate`` (normal mode), group expansion,
    ``_validate_reset_consistency`` (exit 2), then ``compute_ram_layout``,
    ``_validate_group_roles``, ``_validate_role_widths`` and
    ``_validate_register_layout`` (exit 3), registry, diagnostics, layouts,
    ``telemetry_reg_end_exclusive`` and config hash. Runs in normal and DEMO
    mode before any emitter, PATH check or write.

    Args:
        config: Config returned by ``parse_config``.

    Returns:
        The normalized model.

    Raises:
        InputError: For production gate or reset-protocol inconsistency.
        ModelError: For derived model or limit violations.
    """
    # Input class gates (exit 2) run before any derived model check (exit 3);
    # everything runs before emitters, the PATH check and any write
    # (communication_artifact_generator.md, Statik dogrulama ve hata davranisi).
    _validate_production_gate(config)
    expanded = expand_register_groups(
        config.registers, config.register_groups, config.root
    )
    _validate_reset_consistency(expanded)
    ram_layout = compute_ram_layout(config)
    _validate_group_roles(config, expanded)
    _validate_role_widths(expanded)
    _validate_register_layout(expanded, config.system)
    version_word = compute_version_word(config.metadata.protocol_version)
    cells = build_registry(expanded, config.system, version_word)
    diagnostics = build_diagnostics(config, cells)
    descriptor_layout = _descriptor_layout(cells)
    diagnostic_layout = _diagnostic_layout(cells)
    # 17-bit boundary value of the fixed telemetry window (adresleme mimarisi,
    # Sabit telemetry penceresi); equality is enforced by the config parser.
    telemetry_end = config.system.telemetry_reg_base + config.system.reg_map_size_bytes
    return NormalizedModel(
        demo=config.demo,
        production=not config.demo,
        metadata=config.metadata,
        version_word=version_word,
        system=config.system,
        telemetry_reg_end_exclusive=telemetry_end,
        service_limits=config.service_limits,
        regions=ram_layout.regions,
        aliases=ram_layout.aliases,
        ram_blocks=ram_layout.ram_blocks,
        region_size_bytes=ram_layout.region_size_bytes,
        total_ram_size_bytes=ram_layout.total_ram_size_bytes,
        cells=cells,
        diagnostics=diagnostics,
        descriptor_layout=descriptor_layout,
        diagnostic_layout=diagnostic_layout,
        config_hash=compute_config_hash(config),
        generator_version=GENERATOR_VERSION,
        schema_version=SCHEMA_VERSION,
    )


def crc16_ccitt_false(data: bytes) -> int:
    """Compute CRC-16/CCITT-FALSE with the PROTOCOL_SPEC parameters.

    Implements: SUB-GEN-022, MOD-GEN-023

    Table-driven, MSB-first implementation using ``PROTOCOL_SPEC["crc"]`` poly,
    init, refin, refout and xorout.

    Args:
        data: Bytes from DIRECTION to the last payload byte.

    Returns:
        The 16-bit CRC value.
    """
    crc_spec = PROTOCOL_SPEC["crc"]
    poly = crc_spec["poly"]
    # MSB-first lookup table: entry i is the register after shifting byte i
    # through the generator polynomial (crc_and_examples_spec.md, CRC parameters).
    table: list[int] = []
    for index in range(256):
        value = index << 8
        for _ in range(8):
            value = (value << 1) ^ poly if value & 0x8000 else value << 1
            value &= 0xFFFF
        table.append(value)
    crc = crc_spec["init"]
    for data_byte in data:
        # refin is false for CCITT-FALSE; reflection is applied only if requested.
        in_byte = data_byte
        if crc_spec["refin"]:
            in_byte = int(f"{data_byte:08b}"[::-1], 2)
        crc = ((crc << 8) & 0xFFFF) ^ table[((crc >> 8) ^ in_byte) & 0xFF]
    if crc_spec["refout"]:
        crc = int(f"{crc:016b}"[::-1], 2)
    return (crc ^ crc_spec["xorout"]) & 0xFFFF


def encode_frame(
    direction: int,
    cmd: int,
    region: int,
    alias: int,
    offset: int,
    length: int,
    payload: bytes,
    *,
    allow_invalid: bool = False,
) -> bytes:
    """Encode one wire frame with HEADER and big-endian CRC.

    Implements: MOD-GEN-023

    Frame: HEADER, DIRECTION, CMD, REGION, ALIAS, OFFSET (2 BE), LENGTH (2 BE),
    payload, CRC_MSB, CRC_LSB; CRC covers DIRECTION..payload. Normal builder
    rules: direction and CMD must be a PROTOCOL_SPEC ``commands_by_direction``
    pair; GET request requires ``payload == b""``; SET request, GET response
    and telemetry require ``len(payload) == length``; byte fields 0..255,
    OFFSET and LENGTH 0..MAX_WIRE_LENGTH, LENGTH positive. With
    ``allow_invalid`` these rules are skipped (explicit negative example mode)
    and the CRC is still correct.

    Args:
        direction: DIRECTION byte.
        cmd: CMD byte.
        region: REGION byte.
        alias: ALIAS byte.
        offset: OFFSET value.
        length: LENGTH value.
        payload: Payload bytes.
        allow_invalid: Explicit negative example mode.

    Returns:
        The encoded frame.

    Raises:
        ValueError: If a normal builder rule is violated.
    """
    byte_order = PROTOCOL_SPEC["byte_order"]
    sizes = PROTOCOL_SPEC["field_sizes"]
    if not allow_invalid:
        # The normal builder only accepts direction/CMD pairs of the protocol
        # definition; negative examples need the explicit allow_invalid mode
        # (communication_artifact_generator.md, Paket, CRC ve ornek yardimcilari).
        direction_names = {
            code: name for name, code in PROTOCOL_SPEC["directions"].items()
        }
        command_names = {code: name for name, code in PROTOCOL_SPEC["commands"].items()}
        direction_name = direction_names.get(direction)
        if direction_name is None:
            raise ValueError(f"unsupported DIRECTION 0x{direction:02X}")
        command_name = command_names.get(cmd)
        allowed_commands = PROTOCOL_SPEC["commands_by_direction"][direction_name]
        if command_name not in allowed_commands:
            raise ValueError(
                f"CMD 0x{cmd:02X} is not supported for direction {direction_name}"
            )
        for field_name, value in (("REGION", region), ("ALIAS", alias)):
            if not 0 <= value <= 0xFF:
                raise ValueError(f"{field_name} {value} is outside 0..255")
        if not 0 <= offset <= MAX_WIRE_LENGTH:
            raise ValueError(f"OFFSET {offset} is outside 0..{MAX_WIRE_LENGTH}")
        if not 1 <= length <= MAX_WIRE_LENGTH:
            raise ValueError(f"LENGTH {length} is outside 1..{MAX_WIRE_LENGTH}")
        # LENGTH is interpreted by CMD and direction: a GET request carries no
        # payload and announces the requested length; SET requests, GET responses
        # and telemetry carry exactly LENGTH payload bytes
        # (communication_artifact_generator.md, Paket, CRC ve ornek yardimcilari).
        is_host_request = direction_name == "HOST_TO_FPGA"
        if is_host_request and command_name in ("GET_RAM", "GET_REG"):
            if payload != b"":
                raise ValueError("a GET request must have an empty payload")
        elif len(payload) != length:
            raise ValueError(f"payload has {len(payload)} bytes but LENGTH is {length}")
    # Frame layout: HEADER, DIRECTION, CMD, REGION, ALIAS, OFFSET, LENGTH, payload
    # and CRC; the CRC covers DIRECTION .. last payload byte and is appended
    # big-endian, also in negative examples (crc_and_examples_spec.md).
    body = (
        bytes((direction, cmd, region, alias))
        + offset.to_bytes(sizes["OFFSET"], byte_order)
        + length.to_bytes(sizes["LENGTH"], byte_order)
        + payload
    )
    crc = crc16_ccitt_false(body)
    header = bytes(PROTOCOL_SPEC["header"])
    return header + body + crc.to_bytes(sizes["CRC"], byte_order)


def build_examples(model: NormalizedModel) -> tuple[ExampleRecord, ...]:
    """Build every ICD example from the published model.

    Implements: SUB-GEN-022, MOD-GEN-027, SYS-CRC-009, SUB-GEN-056

    Calls, in order, ``_build_basic_examples``, ``_build_limit_examples``,
    ``_build_descriptor_write_example``, ``_build_full_setup_example``,
    ``_build_full64_diagnostic_example``, ``_build_nonzero_offset_ram_example``,
    ``_build_mixed_telemetry_example`` and ``_build_invalid_examples``. Each
    branch is evaluated independently; an inapplicable branch never rejects
    the profile. DEMO frames are recomputed from the DEMO model.

    Args:
        model: Normalized model.

    Returns:
        Example records with unique example_id values.
    """
    # Every branch is evaluated independently; an inapplicable branch yields a
    # not-applicable record and never rejects the profile (Paket, CRC ve ornek
    # yardimcilari).
    records: list[ExampleRecord] = []
    records.extend(_build_basic_examples(model))
    records.extend(_build_limit_examples(model))
    records.append(_build_descriptor_write_example(model))
    records.append(_build_full_setup_example(model))
    records.append(_build_full64_diagnostic_example(model))
    records.append(_build_nonzero_offset_ram_example(model))
    records.append(_build_mixed_telemetry_example(model))
    records.extend(_build_invalid_examples(model))
    # Preconditions are bound to the published model values after every branch
    # has been evaluated, so each card states its own capacity and layout needs.
    return tuple(
        replace(record, preconditions=_example_preconditions(model, record))
        for record in records
    )


def emit_comm_address_config_pkg(model: NormalizedModel) -> str:
    """Emit COMM_ADDRESS_CONFIG_PKG VHDL text.

    Implements: SUB-GEN-074, SUB-PKG-002, SUB-PKG-026, SUB-GEN-051, SYS-ADR-006, SUB-PKG-006

    Contents: ``t_comm_addr`` unsigned(15 downto 0), ``t_addr_boundary``
    unsigned(16 downto 0), C_ADDR_WIDTH, C_COMM_BYTES_PER_ADDR,
    C_ALGO_BYTES_PER_ADDR, C_ADDRESS_SPACE_BYTES (natural 65536),
    C_TELEMETRY_REG_BASE, C_REG_MAP_SIZE_BYTES, C_TELEMETRY_REG_END_EXCLUSIVE
    (natural, model value), C_MAX_TELEMETRY_PAYLOAD_BYTES,
    C_MAX_SERVICE_SIZE_SET_RAM/GET_RAM/SET_REG/GET_REG, C_PROTOCOL_VERSION_WORD,
    C_HEADER_BYTE_0..2, C_DIR_HOST_TO_FPGA, C_DIR_FPGA_TO_HOST, C_CMD_<name>,
    C_CRC_POLY, C_CRC_INIT, C_CRC_XOROUT, C_CRC_REFIN, C_CRC_REFOUT,
    C_UART_BAUD, C_UART_DATA_BITS, natural codes C_UART_PARITY_CODE_NONE/EVEN/
    ODD and C_UART_STOP_CODE_1/1_5/2 with selected C_UART_PARITY_CODE and
    C_UART_STOP_CODE (types independent of COMM_PKG enums). Values come from
    the model and PROTOCOL_SPEC; no Q/J/W, clock divider or timing value.

    Args:
        model: Normalized model.

    Returns:
        Complete package text.
    """
    system = model.system
    limits = model.service_limits
    crc = PROTOCOL_SPEC["crc"]
    uart = PROTOCOL_SPEC["uart"]
    width = system.addr_width
    comm_bpa = system.comm_bytes_per_addr
    algo_bpa = system.algo_bytes_per_addr
    reg_base = system.telemetry_reg_base
    reg_size = system.reg_map_size_bytes
    reg_end = model.telemetry_reg_end_exclusive
    telemetry_max = system.max_telemetry_payload_bytes
    byte_type = "std_logic_vector(7 downto 0)"
    crc_type = "std_logic_vector(15 downto 0)"
    # Every value is serialized from the normalized model or PROTOCOL_SPEC. This
    # package is the single numeric owner of these literals and holds no Q/J/W,
    # clock divider or timing value (communication_artifact_generator.md,
    # COMM_ADDRESS_CONFIG_PKG; ortak_rtl_package_sozlesmesi.md, Sistem siniri).
    lines = [
        "",
        "library ieee;",
        "use ieee.std_logic_1164.all;",
        "use ieee.numeric_std.all;",
        "",
        "package COMM_ADDRESS_CONFIG_PKG is",
        "",
        "  -- Wire and internal address (16 bit) and widened boundary (17 bit).",
        f"  subtype t_comm_addr is unsigned({width - 1} downto 0);",
        f"  subtype t_addr_boundary is unsigned({width} downto 0);",
        "",
        "  -- Fixed V1 address profile and telemetry REG source window.",
        f"  constant C_ADDR_WIDTH : positive := {width};",
        f"  constant C_COMM_BYTES_PER_ADDR : positive := {comm_bpa};",
        f"  constant C_ALGO_BYTES_PER_ADDR : positive := {algo_bpa};",
        f"  constant C_ADDRESS_SPACE_BYTES : natural := {ADDRESS_SPACE_BYTES};",
        f"  constant C_TELEMETRY_REG_BASE : natural := 16#{reg_base:04X}#;",
        f"  constant C_REG_MAP_SIZE_BYTES : natural := 16#{reg_size:04X}#;",
        "  -- Model value telemetry_reg_base + reg_map_size_bytes (17-bit bound).",
        f"  constant C_TELEMETRY_REG_END_EXCLUSIVE : natural := 16#{reg_end:X}#;",
        "",
        "  -- Telemetry payload ceiling and the four host service ceilings in",
        "  -- bytes; consumers and entity generics bind to these constants only.",
        f"  constant C_MAX_TELEMETRY_PAYLOAD_BYTES : positive := {telemetry_max};",
    ]
    # One shared constant per service ceiling so that every generated consumer
    # and entity generic uses the same value (SYSTEM_CONFIG, servis tavanlari).
    service_limits = (
        ("SET_RAM", limits.max_set_ram_bytes),
        ("GET_RAM", limits.max_get_ram_bytes),
        ("SET_REG", limits.max_set_reg_bytes),
        ("GET_REG", limits.max_get_reg_bytes),
    )
    for name, value in service_limits:
        lines.append(f"  constant C_MAX_SERVICE_SIZE_{name} : positive := {value};")
    # VERSION_WORD = (major<<24)|(minor<<16)|(patch<<8) is derived once in the
    # model from METADATA protocol_version; no independent literal is written.
    version_literal = _vhdl_slv_literal(model.version_word, 32)
    lines.extend(
        (
            "",
            "  -- Protocol version word derived from METADATA protocol_version.",
            "  constant C_PROTOCOL_VERSION_WORD : std_logic_vector(31 downto 0) :=",
            f"    {version_literal};",
            "",
            "  -- Fixed wire protocol fields.",
        )
    )
    for index, value in enumerate(PROTOCOL_SPEC["header"]):
        literal = _vhdl_slv_literal(value, 8)
        lines.append(f"  constant C_HEADER_BYTE_{index} : {byte_type} := {literal};")
    for name, value in PROTOCOL_SPEC["directions"].items():
        literal = _vhdl_slv_literal(value, 8)
        lines.append(f"  constant C_DIR_{name} : {byte_type} := {literal};")
    for name, value in PROTOCOL_SPEC["commands"].items():
        literal = _vhdl_slv_literal(value, 8)
        lines.append(f"  constant C_CMD_{name} : {byte_type} := {literal};")
    crc_literals = (
        ("POLY", crc["poly"]),
        ("INIT", crc["init"]),
        ("XOROUT", crc["xorout"]),
    )
    for name, value in crc_literals:
        literal = _vhdl_slv_literal(value, 16)
        lines.append(f"  constant C_CRC_{name} : {crc_type} := {literal};")
    for name, flag in (("REFIN", crc["refin"]), ("REFOUT", crc["refout"])):
        vhdl_flag = "true" if flag else "false"
        lines.append(f"  constant C_CRC_{name} : boolean := {vhdl_flag};")
    # UART link references use plain natural codes, one named constant per parity
    # and stop value, independent of the COMM_PKG enumerations (COMM_ADDRESS_
    # CONFIG_PKG, UART link referans degerleri).
    parity = uart["parity"]
    stop = uart["stop_bits"].replace(".", "_")
    lines.extend(
        (
            "",
            "  -- UART link reference values; codes are plain naturals independent",
            "  -- of the COMM_PKG enumerations.",
            f"  constant C_UART_BAUD : positive := {uart['baud']};",
            f"  constant C_UART_DATA_BITS : positive := {uart['data_bits']};",
        )
    )
    for code, value in enumerate(PROTOCOL_SPEC["uart_parity_values"]):
        lines.append(f"  constant C_UART_PARITY_CODE_{value} : natural := {code};")
    for code, value in enumerate(PROTOCOL_SPEC["uart_stop_values"]):
        symbol = value.replace(".", "_")
        lines.append(f"  constant C_UART_STOP_CODE_{symbol} : natural := {code};")
    lines.extend(
        (
            f"  constant C_UART_PARITY_CODE : natural := C_UART_PARITY_CODE_{parity};",
            f"  constant C_UART_STOP_CODE : natural := C_UART_STOP_CODE_{stop};",
            "",
            "end package COMM_ADDRESS_CONFIG_PKG;",
        )
    )
    header = _vhdl_package_header(model, "COMM_ADDRESS_CONFIG_PKG")
    return header + "\n".join(lines) + "\n"


def emit_mem_layout_pkg(model: NormalizedModel) -> str:
    """Emit MEM_LAYOUT_PKG VHDL text.

    Implements: SUB-GEN-076, SUB-PKG-006

    Uses COMM_ADDRESS_CONFIG_PKG. ``t_region_id`` and ``t_alias_id`` are enums
    of VHDL_REGION_ID_PREFIX/VHDL_ALIAS_ID_PREFIX + name in declaration order;
    ``t_layout_addr``, ``t_region_addr_array``, ``t_alias_addr_array`` and
    ``t_alias_count_array`` (positive) exactly as specified; constants
    C_REGION_BASE_COMM/ALGO, C_ALIAS_OFFSET_COMM/ALGO, C_ALIAS_LENGTH_COMM/ALGO,
    C_REGION_SIZE_BYTES, C_TOTAL_RAM_SIZE_BYTES, C_REGION_COUNT, C_ALIAS_COUNT
    with initial literals only. No ASCII wire code, no deferred constant.

    Args:
        model: Normalized model.

    Returns:
        Complete package text.
    """
    region_ids = [VHDL_REGION_ID_PREFIX + region.name for region in model.regions]
    alias_ids = [VHDL_ALIAS_ID_PREFIX + alias.name for alias in model.aliases]
    lines = [
        "",
        "library ieee;",
        "use ieee.std_logic_1164.all;",
        "use ieee.numeric_std.all;",
        "",
        "use work.COMM_ADDRESS_CONFIG_PKG.all;",
        "",
        "package MEM_LAYOUT_PKG is",
        "",
        "  -- Symbolic identifiers in declaration order; wire codes are not used.",
        "  type t_region_id is (",
        ",\n".join(f"    {symbol}" for symbol in region_ids),
        "  );",
        "  type t_alias_id is (",
        ",\n".join(f"    {symbol}" for symbol in alias_ids),
        "  );",
        "",
        "  subtype t_layout_addr is unsigned(C_ADDR_WIDTH-1 downto 0);",
        "  type t_region_addr_array is array(t_region_id) of t_layout_addr;",
        "  type t_alias_addr_array  is array(t_alias_id) of t_layout_addr;",
        "  type t_alias_count_array is array(t_alias_id) of positive;",
        "",
        f"  constant C_REGION_COUNT : positive := {len(model.regions)};",
        f"  constant C_ALIAS_COUNT : positive := {len(model.aliases)};",
    ]
    # Address arrays are complete initial literals (no deferred constant). ALGO
    # values are the byte values divided by the ALGO bytes per address, computed
    # once in compute_ram_layout (communication_artifact_generator.md, RAM
    # yerlesimi step 5 and MEM_LAYOUT_PKG).
    address_tables = (
        (
            "C_REGION_BASE_COMM",
            "t_region_addr_array",
            region_ids,
            [region.base_bytes for region in model.regions],
        ),
        (
            "C_REGION_BASE_ALGO",
            "t_region_addr_array",
            region_ids,
            [region.base_words for region in model.regions],
        ),
        (
            "C_ALIAS_OFFSET_COMM",
            "t_alias_addr_array",
            alias_ids,
            [alias.offset_bytes for alias in model.aliases],
        ),
        (
            "C_ALIAS_OFFSET_ALGO",
            "t_alias_addr_array",
            alias_ids,
            [alias.offset_words for alias in model.aliases],
        ),
    )
    for const_name, type_name, symbols, values in address_tables:
        items = [
            f"    {symbol} => to_unsigned(16#{value:04X}#, C_ADDR_WIDTH)"
            for symbol, value in zip(symbols, values, strict=True)
        ]
        lines.extend(
            (
                "",
                f"  constant {const_name} : {type_name} := (",
                ",\n".join(items),
                "  );",
            )
        )
    # Quantities live in separate positive arrays instead of the 16-bit address
    # type, so an alias length can never wrap (MEM_LAYOUT_PKG, Miktarlar).
    count_tables = (
        ("C_ALIAS_LENGTH_COMM", [alias.size_bytes for alias in model.aliases]),
        ("C_ALIAS_LENGTH_ALGO", [alias.size_words for alias in model.aliases]),
    )
    for const_name, values in count_tables:
        items = [
            f"    {symbol} => {value}"
            for symbol, value in zip(alias_ids, values, strict=True)
        ]
        lines.extend(
            (
                "",
                f"  constant {const_name} : t_alias_count_array := (",
                ",\n".join(items),
                "  );",
            )
        )
    total_size = model.total_ram_size_bytes
    lines.extend(
        (
            "",
            "  -- Byte sizes of one region and of the whole RAM.",
            f"  constant C_REGION_SIZE_BYTES : positive := {model.region_size_bytes};",
            f"  constant C_TOTAL_RAM_SIZE_BYTES : positive := {total_size};",
            "",
            "end package MEM_LAYOUT_PKG;",
        )
    )
    header = _vhdl_package_header(model, "MEM_LAYOUT_PKG")
    return header + "\n".join(lines) + "\n"


def emit_ram_address_map_pkg(model: NormalizedModel) -> str:
    """Emit RAM_ADDRESS_MAP_PKG VHDL text (declaration and body).

    Implements: SUB-PKG-006

    Contents: ``t_ram_map_entry`` and ``t_ram_map`` as specified,
    C_RAM_BLOCK_COUNT, C_GET_RAM_LEGAL_BLOCK_COUNT aliased to
    C_RAM_BLOCK_COUNT, C_RAM_MAP(0..count-1) in region-major, alias
    declaration order with literal codes, bases and sizes, result record
    ``found, ram_block_base, alias_size_bytes`` (no match: false,0,0),
    stateless functions ``find_ram_by_wire``, ``region_present``,
    ``alias_present``, ``ram_entry_contains_span`` (length 0 never matches,
    compared in widened bits) and ``ram_entry_offset``. No FSM or storage.

    Args:
        model: Normalized model.

    Returns:
        Complete package text.
    """
    count = len(model.ram_blocks)
    # One C_RAM_MAP entry per legal region/alias block in region-major, alias
    # declaration order; codes, bases and sizes are literals taken from the model
    # so that no consumer recomputes addresses (adresleme_ve_namespace_mimarisi.md,
    # RAM yapilandirmasi ve yerlesim; ortak_rtl_package_sozlesmesi.md, Sistem
    # siniri ve bilesenler).
    entries: list[str] = []
    for index, block in enumerate(model.ram_blocks):
        separator = "," if index < count - 1 else ""
        region_literal = _vhdl_slv_literal(ord(block.region_code), 8)
        alias_literal = _vhdl_slv_literal(ord(block.alias_code), 8)
        entries.append(
            f"    {index} => (region_code => {region_literal}, "
            f"alias_code => {alias_literal},"
        )
        entries.append(
            f"      ram_block_base => to_unsigned({block.base}, 16), "
            f"alias_size_bytes => {block.size_bytes})"
            f"{separator}"
            f"  -- {block.region_name}/{block.alias_name}"
        )
    lines = [
        _vhdl_package_header(model, "RAM_ADDRESS_MAP_PKG").rstrip("\n"),
        "library ieee;",
        "use ieee.std_logic_1164.all;",
        "use ieee.numeric_std.all;",
        "",
        "use work.comm_address_config_pkg.all;",
        "",
        "package ram_address_map_pkg is",
        "",
        "  type t_ram_map_entry is record",
        "    region_code      : std_logic_vector(7 downto 0);",
        "    alias_code       : std_logic_vector(7 downto 0);",
        "    ram_block_base   : t_comm_addr;",
        "    alias_size_bytes : positive;",
        "  end record;",
        "",
        "  type t_ram_map is array (natural range <>) of t_ram_map_entry;",
        "",
        f"  constant C_RAM_BLOCK_COUNT : positive := {count};",
        "  constant C_GET_RAM_LEGAL_BLOCK_COUNT : positive := C_RAM_BLOCK_COUNT;",
        "",
        "  constant C_RAM_MAP : t_ram_map(0 to C_RAM_BLOCK_COUNT - 1) := (",
        *entries,
        "  );",
        "",
        "  type t_ram_lookup_result is record",
        "    found            : boolean;",
        "    ram_block_base   : t_comm_addr;",
        "    alias_size_bytes : natural;",
        "  end record;",
        "",
        "  constant C_RAM_LOOKUP_NONE : t_ram_lookup_result := (",
        "    found => false, ram_block_base => (others => '0'),",
        "    alias_size_bytes => 0);",
        "",
        "  function find_ram_by_wire(",
        "    region_code : std_logic_vector(7 downto 0);",
        "    alias_code  : std_logic_vector(7 downto 0)) return t_ram_lookup_result;",
        "  function region_present(",
        "    region_code : std_logic_vector(7 downto 0)) return boolean;",
        "  function alias_present(",
        "    alias_code : std_logic_vector(7 downto 0)) return boolean;",
        "  function ram_entry_contains_span(",
        "    entry  : t_ram_map_entry;",
        "    addr   : t_comm_addr;",
        "    length : unsigned(15 downto 0)) return boolean;",
        "  function ram_entry_offset(",
        "    entry : t_ram_map_entry;",
        "    addr  : t_comm_addr) return t_comm_addr;",
        "",
        "end package ram_address_map_pkg;",
        "",
        "package body ram_address_map_pkg is",
        "",
        "  function find_ram_by_wire(",
        "    region_code : std_logic_vector(7 downto 0);",
        "    alias_code  : std_logic_vector(7 downto 0)) return t_ram_lookup_result is",
        "  begin",
        "    for i in C_RAM_MAP'range loop",
        "      if C_RAM_MAP(i).region_code = region_code and",
        "         C_RAM_MAP(i).alias_code = alias_code then",
        "        return (found => true,",
        "                ram_block_base => C_RAM_MAP(i).ram_block_base,",
        "                alias_size_bytes => C_RAM_MAP(i).alias_size_bytes);",
        "      end if;",
        "    end loop;",
        "    return C_RAM_LOOKUP_NONE;",
        "  end function find_ram_by_wire;",
        "",
        "  function region_present(",
        "    region_code : std_logic_vector(7 downto 0)) return boolean is",
        "  begin",
        "    for i in C_RAM_MAP'range loop",
        "      if C_RAM_MAP(i).region_code = region_code then",
        "        return true;",
        "      end if;",
        "    end loop;",
        "    return false;",
        "  end function region_present;",
        "",
        "  function alias_present(",
        "    alias_code : std_logic_vector(7 downto 0)) return boolean is",
        "  begin",
        "    for i in C_RAM_MAP'range loop",
        "      if C_RAM_MAP(i).alias_code = alias_code then",
        "        return true;",
        "      end if;",
        "    end loop;",
        "    return false;",
        "  end function alias_present;",
        "",
        "  -- Length 0 never matches; the end is compared in 17 bits so that",
        "  -- addr + length cannot wrap around the 16-bit address space.",
        "  function ram_entry_contains_span(",
        "    entry  : t_ram_map_entry;",
        "    addr   : t_comm_addr;",
        "    length : unsigned(15 downto 0)) return boolean is",
        "    variable v_span_end  : t_addr_boundary;",
        "    variable v_entry_end : t_addr_boundary;",
        "  begin",
        "    if length = 0 or addr < entry.ram_block_base then",
        "      return false;",
        "    end if;",
        "    v_span_end := resize(addr, 17) + resize(length, 17);",
        "    v_entry_end := resize(entry.ram_block_base, 17)",
        "      + to_unsigned(entry.alias_size_bytes, 17);",
        "    return v_span_end <= v_entry_end;",
        "  end function ram_entry_contains_span;",
        "",
        "  function ram_entry_offset(",
        "    entry : t_ram_map_entry;",
        "    addr  : t_comm_addr) return t_comm_addr is",
        "  begin",
        "    return addr - entry.ram_block_base;",
        "  end function ram_entry_offset;",
        "",
        "end package body ram_address_map_pkg;",
    ]
    return "\n".join(lines) + "\n"


def emit_reg_address_map_pkg(model: NormalizedModel) -> str:
    """Emit REG_ADDRESS_MAP_PKG VHDL text (declaration and body).

    Implements: MOD-GEN-004, SUB-GEN-041, SUB-GEN-047, MOD-TXP-005, SUB-PKG-006

    Contents: canonical types (``t_reg_id`` of VHDL_REG_ID_PREFIX + name,
    access, shape, effect and commit domain literals from the VHDL_* maps),
    ``t_reg_map_entry`` with ``host_access`` and ``t_reg_map``, C_REG_MAP,
    address-sorted id array, C_REG_RESET_VALUE, C_REG_RESERVED_MASK,
    C_REG_WRITE_MASK (widest-cell slv, right aligned, 64-bit as 16 hex
    digits), field LSB/WIDTH/MSB/MASK and enum constants, MODE closed enum
    helper, C_TELEMETRY_DESCRIPTOR_COUNT, C_DESC_BLOCK_BASE,
    C_DESC_STRIDE_BYTES, C_DIAG_SLOT_COUNT, diagnostic base and stride, one
    slot-index symbol per member (RESERVED_RAM_ACCESS included), event to
    ERROR_STATUS mask, and stateless helpers readable, writable,
    telemetry_readable, find_cell (found + reg_id) and segment, full-cell,
    GET, SET and telemetry span validity. Masks are taken from the model.

    Args:
        model: Normalized model.

    Returns:
        Complete package text.
    """
    cells = model.cells
    reg_ids = [VHDL_REG_ID_PREFIX + cell.name for cell in cells]
    # The widest cell fixes the element width of the reset and mask arrays; a
    # narrower value is right aligned with zero upper bits and a 64-bit value is
    # written as 16 hex digits without 32-bit integer conversion
    # (communication_artifact_generator.md, REG_ADDRESS_MAP_PKG, C_REG_RESET_VALUE).
    max_width = max(cell.width_bits for cell in cells)
    # Address-ordered ID array for sequential span walks; it holds IDs only, so no
    # second address table exists (REG_ADDRESS_MAP_PKG, C_REG_MAP row).
    addr_order = sorted(range(len(cells)), key=lambda index: cells[index].address)
    lines: list[str] = [
        "library ieee;",
        "use ieee.std_logic_1164.all;",
        "use ieee.numeric_std.all;",
        "",
        "use work.COMM_ADDRESS_CONFIG_PKG.all;",
        "",
        "package REG_ADDRESS_MAP_PKG is",
        "",
        "    -- Canonical register types.",
        "    type t_reg_id is (",
        ",\n".join(f"        {reg_id}" for reg_id in reg_ids),
        "    );",
    ]
    # Enum literals are taken from the VHDL_* maps in canonical value order, so the
    # Python/JSON spelling (e.g. NONE, MODE, DESCRIPTOR) and the VHDL literal
    # (COMMIT_NONE, COMMIT_MODE, COMMIT_DESCRIPTOR) are bound in one place
    # (communication_artifact_generator.md, Izinli degerler; REG_ADDRESS_MAP_PKG).
    enum_types = (
        ("t_reg_access", ACCESS_VALUES, VHDL_ACCESS_LITERALS),
        ("t_reg_shape", SHAPE_VALUES, VHDL_SHAPE_LITERALS),
        ("t_reg_read_effect", READ_EFFECT_VALUES, VHDL_READ_EFFECT_LITERALS),
        ("t_reg_write_effect", WRITE_EFFECT_VALUES, VHDL_WRITE_EFFECT_LITERALS),
        ("t_reg_commit_domain", COMMIT_DOMAIN_VALUES, VHDL_COMMIT_DOMAIN_LITERALS),
    )
    for type_name, values, literals in enum_types:
        literal_list = ", ".join(literals[value] for value in values)
        lines.append(f"    type {type_name} is ({literal_list});")
    # The record uses the canonical field set; the access field is host_access
    # (Isimler ve kodlar, Record erisim alani).
    lines += [
        "",
        "    type t_reg_map_entry is record",
        "        base_addr     : unsigned(C_ADDR_WIDTH-1 downto 0);",
        "        size_bytes    : positive;",
        "        host_access   : t_reg_access;",
        "        read_shape    : t_reg_shape;",
        "        write_shape   : t_reg_shape;",
        "        read_effect   : t_reg_read_effect;",
        "        write_effect  : t_reg_write_effect;",
        "        commit_domain : t_reg_commit_domain;",
        "    end record;",
        "    type t_reg_map is array(t_reg_id) of t_reg_map_entry;",
        "    type t_reg_id_array is array(natural range <>) of t_reg_id;",
        "    type t_reg_flag_array is array(t_reg_id) of boolean;",
        "",
        "    -- find_cell result; reg_id is only meaningful when found is true.",
        "    type t_reg_find_result is record",
        "        found  : boolean;",
        "        reg_id : t_reg_id;",
        "    end record;",
        "",
        f"    constant C_REG_COUNT : positive := {len(cells)};",
        f"    constant C_REG_VALUE_WIDTH : positive := {max_width};",
        "    subtype t_reg_value is",
        "        std_logic_vector(C_REG_VALUE_WIDTH-1 downto 0);",
        "    type t_reg_value_array is array(t_reg_id) of t_reg_value;",
        "",
        "    constant C_REG_MAP : t_reg_map := (",
    ]
    map_entries: list[str] = []
    for reg_id, cell in zip(reg_ids, cells, strict=True):
        base_addr = f"to_unsigned(16#{cell.address:04X}#, C_ADDR_WIDTH)"
        access = VHDL_ACCESS_LITERALS[cell.access]
        read_shape = VHDL_SHAPE_LITERALS[cell.read_shape]
        write_shape = VHDL_SHAPE_LITERALS[cell.write_shape]
        read_effect = VHDL_READ_EFFECT_LITERALS[cell.read_effect]
        write_effect = VHDL_WRITE_EFFECT_LITERALS[cell.write_effect]
        commit_domain = VHDL_COMMIT_DOMAIN_LITERALS[cell.commit_domain]
        entry = [
            f"        {reg_id} => (",
            f"            base_addr     => {base_addr},",
            f"            size_bytes    => {cell.size_bytes},",
            f"            host_access   => {access},",
            f"            read_shape    => {read_shape},",
            f"            write_shape   => {write_shape},",
            f"            read_effect   => {read_effect},",
            f"            write_effect  => {write_effect},",
            f"            commit_domain => {commit_domain}",
            "        )",
        ]
        map_entries.append("\n".join(entry))
    lines.append(",\n".join(map_entries))
    lines += [
        "    );",
        "",
        "    -- Register IDs in ascending address order.",
        "    constant C_REG_ID_BY_ADDR : t_reg_id_array(0 to C_REG_COUNT-1) := (",
        ",\n".join(
            f"        {position} => {reg_ids[index]}"
            for position, index in enumerate(addr_order)
        ),
        "    );",
    ]
    # Reset, RESERVED_MASK and WRITE_MASK values are taken from the model so that
    # VHDL and JSON share one derivation (REG_ADDRESS_MAP_PKG, RESERVED_MASK,
    # WRITE_MASK).
    value_arrays = (
        ("C_REG_RESET_VALUE", tuple(cell.reset for cell in cells)),
        ("C_REG_RESERVED_MASK", tuple(cell.reserved_mask for cell in cells)),
        ("C_REG_WRITE_MASK", tuple(cell.write_mask for cell in cells)),
    )
    for const_name, values in value_arrays:
        lines.append("")
        lines.append(f"    constant {const_name} : t_reg_value_array := (")
        lines.append(
            ",\n".join(
                f"        {reg_id} => {_vhdl_slv_literal(value, max_width)}"
                for reg_id, value in zip(reg_ids, values, strict=True)
            )
        )
        lines.append("    );")
    # readable, writable and telemetry_readable are model properties; the helpers
    # only look them up so the rule is derived once (REG_ADDRESS_MAP_PKG, Helper).
    flag_arrays = (
        ("C_REG_READABLE", tuple(cell.readable for cell in cells)),
        ("C_REG_WRITABLE", tuple(cell.writable for cell in cells)),
        ("C_REG_TELEMETRY_READABLE", tuple(cell.telemetry_readable for cell in cells)),
    )
    for const_name, flags in flag_arrays:
        lines.append("")
        lines.append(f"    constant {const_name} : t_reg_flag_array := (")
        lines.append(
            ",\n".join(
                f"        {reg_id} => {'true' if flag else 'false'}"
                for reg_id, flag in zip(reg_ids, flags, strict=True)
            )
        )
        lines.append("    );")
    # Field constants are emitted once per owner: a direct cell uses its own name
    # and group members use the group name, because group expansion copies the
    # fields tuple unchanged into every member (REG_ADDRESS_MAP_PKG, Field
    # constants: LSB, WIDTH, MSB and a MASK in cell width).
    seen_owners: set[str] = set()
    for cell in cells:
        owner = cell.name if cell.group_name is None else cell.group_name
        if not cell.fields or owner in seen_owners:
            continue
        seen_owners.add(owner)
        mask_type = f"std_logic_vector({cell.width_bits - 1} downto 0)"
        lines.append("")
        for field in cell.fields:
            prefix = f"C_{owner}_{field.name}"
            mask = _vhdl_slv_literal(field.mask, cell.width_bits)
            lines += [
                f"    constant {prefix}_LSB : natural := {field.lsb};",
                f"    constant {prefix}_WIDTH : positive := {field.width};",
                f"    constant {prefix}_MSB : natural := {field.msb};",
                f"    constant {prefix}_MASK : {mask_type} := {mask};",
            ]
            # Enum values are vectors in field width (REG_ADDRESS_MAP_PKG, Enum).
            field_type = f"std_logic_vector({field.width - 1} downto 0)"
            for enum_value, label in field.enum_values:
                literal = _vhdl_slv_literal(enum_value, field.width)
                lines.append(
                    f"    constant {prefix}_{label} : {field_type} := {literal};"
                )
    # Descriptor count and descriptor/diagnostic geometry are derived from the
    # expanded REG groups, never counted in the base package
    # (ortak_rtl_package_sozlesmesi.md, Sistem siniri ve bilesenler).
    desc = model.descriptor_layout
    diag = model.diagnostic_layout
    lines += [
        "",
        "    -- Descriptor and diagnostic group geometry.",
        f"    constant C_TELEMETRY_DESCRIPTOR_COUNT : natural := {desc.count};",
        f"    constant C_DESC_BLOCK_BASE : natural := 16#{desc.base:04X}#;",
        f"    constant C_DESC_STRIDE_BYTES : positive := {desc.stride};",
        f"    constant C_DESC_SIZE_BYTES : positive := {desc.size_bytes};",
        f"    constant C_DIAG_SLOT_COUNT : natural := {diag.count};",
        f"    constant C_DIAG_BLOCK_BASE : natural := 16#{diag.base:04X}#;",
        f"    constant C_DIAG_STRIDE_BYTES : positive := {diag.stride};",
        f"    constant C_DIAG_SIZE_BYTES : positive := {diag.size_bytes};",
        "",
        "    -- Diagnostic slot indices in member_names order.",
    ]
    # Event -> ERROR_STATUS mask per slot: one set bit at the bound status_bit
    # and all zero for an unbound slot such as RESERVED_RAM_ACCESS; the TX error
    # pulses take their effective bit from here (register_interface_spec.md,
    # ERROR_STATUS; tx_parser.md, Hatalar ve iptal).
    status_cell = next((cell for cell in cells if cell.role == "ERROR_STATUS"), None)
    if status_cell is None:
        status_width = STATUS_BIT_MAX + 1
    else:
        status_width = status_cell.width_bits
    mask_entries: list[str] = []
    for diagnostic in model.diagnostics:
        slot_name = f"C_DIAG_SLOT_{diagnostic.name}"
        lines.append(f"    constant {slot_name} : natural := {diagnostic.slot};")
        if diagnostic.status_bit is None:
            status_mask = 0
        else:
            status_mask = 1 << diagnostic.status_bit
        mask_literal = _vhdl_slv_literal(status_mask, status_width)
        mask_entries.append(f"        {diagnostic.slot} => {mask_literal}")
    lines += [
        "",
        f"    constant C_ERROR_STATUS_WIDTH : positive := {status_width};",
        "    subtype t_error_status_mask is",
        "        std_logic_vector(C_ERROR_STATUS_WIDTH-1 downto 0);",
        "    type t_diag_status_mask_array is",
        "        array(0 to C_DIAG_SLOT_COUNT-1) of t_error_status_mask;",
        "    constant C_DIAG_STATUS_MASK : t_diag_status_mask_array := (",
        ",\n".join(mask_entries),
        "    );",
    ]
    # Specifications are built once and reused in the declaration and the body,
    # so both subprogram specifications conform token by token.
    spec_readable = "    function readable(reg_id : t_reg_id) return boolean"
    spec_writable = "    function writable(reg_id : t_reg_id) return boolean"
    spec_telemetry = "    function telemetry_readable(reg_id : t_reg_id) return boolean"
    spec_find_cell = (
        "    function find_cell(\n"
        "        addr : unsigned(C_ADDR_WIDTH-1 downto 0)\n"
        "    ) return t_reg_find_result"
    )
    spec_segment = (
        "    function reg_segment_valid(\n"
        "        addr      : natural;\n"
        "        remaining : natural\n"
        "    ) return boolean"
    )
    spec_full_cell = (
        "    function reg_full_cell_valid(\n"
        "        reg_id      : t_reg_id;\n"
        "        addr        : natural;\n"
        "        span_length : natural\n"
        "    ) return boolean"
    )
    span_params = (
        "(\n        addr        : natural;\n"
        "        span_length : natural\n    ) return boolean"
    )
    spec_get = f"    function reg_get_span_valid{span_params}"
    spec_set = f"    function reg_set_span_valid{span_params}"
    spec_telemetry_span = f"    function reg_telemetry_span_valid{span_params}"
    spec_cell_start = (
        "    function reg_cell_start(addr : natural) return t_reg_find_result"
    )
    spec_span = (
        "    function reg_span_valid(\n"
        "        addr        : natural;\n"
        "        span_length : natural;\n"
        "        kind        : t_span_kind\n"
        "    ) return boolean"
    )
    public_specs = [
        spec_readable,
        spec_writable,
        spec_telemetry,
        spec_find_cell,
        spec_segment,
        spec_full_cell,
        spec_get,
        spec_set,
        spec_telemetry_span,
    ]
    # MODE closed enum helper: a MODE value is legal only if every closed enum
    # field holds one of its listed values; the default catalogue yields the
    # 32-bit {0, 1} set (REG_ADDRESS_MAP_PKG, MODE kapali enum helper).
    mode_cell = next((cell for cell in cells if cell.role == "MODE"), None)
    spec_mode = ""
    mode_expr = "true"
    if mode_cell is not None:
        mode_terms: list[str] = []
        for field in mode_cell.fields:
            if not field.enum_closed or not field.enum_values:
                continue
            choices = " or ".join(
                f"value({field.msb} downto {field.lsb}) = "
                f"{_vhdl_slv_literal(enum_value, field.width)}"
                for enum_value, _label in field.enum_values
            )
            mode_terms.append(f"({choices})")
        if mode_terms:
            mode_expr = " and ".join(mode_terms)
        spec_mode = (
            "    function mode_value_is_legal(\n"
            f"        value : std_logic_vector({mode_cell.width_bits - 1} downto 0)\n"
            "    ) return boolean"
        )
        public_specs.append(spec_mode)
    lines += ["", "    -- Stateless helpers; the package holds no FSM or storage."]
    lines += [f"{spec};" for spec in public_specs]
    # Span helpers take native REG addresses; the REG window size is the same
    # model value as C_REG_MAP_SIZE_BYTES of COMM_ADDRESS_CONFIG_PKG.
    window_bytes = model.system.reg_map_size_bytes
    # A span may not jump over a hole, every touched cell must be fully covered,
    # SET may not mix commit domains or join a side-effect cell with another cell
    # and telemetry accepts readable READ_NORMAL cells only (REG_ADDRESS_MAP_PKG,
    # Segment ve tam cell gecerliligi).
    lines += [
        "",
        "end package REG_ADDRESS_MAP_PKG;",
        "",
        "package body REG_ADDRESS_MAP_PKG is",
        "",
        "    -- REG window size of the model (equal to C_REG_MAP_SIZE_BYTES).",
        f"    constant C_REG_WINDOW_BYTES : natural := 16#{window_bytes:04X}#;",
        "",
        "    type t_span_kind is (SPAN_GET, SPAN_SET, SPAN_TELEMETRY);",
        "",
        f"{spec_readable} is",
        "    begin",
        "        return C_REG_READABLE(reg_id);",
        "    end function;",
        "",
        f"{spec_writable} is",
        "    begin",
        "        return C_REG_WRITABLE(reg_id);",
        "    end function;",
        "",
        f"{spec_telemetry} is",
        "    begin",
        "        return C_REG_TELEMETRY_READABLE(reg_id);",
        "    end function;",
        "",
        "    -- Cell containing addr; check found before using reg_id.",
        f"{spec_find_cell} is",
        "        variable v_addr : natural;",
        "        variable v_base : natural;",
        "    begin",
        "        v_addr := to_integer(addr);",
        "        for cell_id in t_reg_id loop",
        "            v_base := to_integer(C_REG_MAP(cell_id).base_addr);",
        "            if v_addr >= v_base",
        "                and v_addr < v_base + C_REG_MAP(cell_id).size_bytes then",
        "                return (found => true, reg_id => cell_id);",
        "            end if;",
        "        end loop;",
        "        return (found => false, reg_id => t_reg_id'left);",
        "    end function;",
        "",
        "    -- Cell that starts exactly at addr.",
        f"{spec_cell_start} is",
        "    begin",
        "        for cell_id in t_reg_id loop",
        "            if to_integer(C_REG_MAP(cell_id).base_addr) = addr then",
        "                return (found => true, reg_id => cell_id);",
        "            end if;",
        "        end loop;",
        "        return (found => false, reg_id => t_reg_id'left);",
        "    end function;",
        "",
        "    -- A cell starts at addr and fits completely in the remaining bytes.",
        f"{spec_segment} is",
        "        variable v_hit : t_reg_find_result;",
        "    begin",
        "        v_hit := reg_cell_start(addr);",
        "        return v_hit.found",
        "            and C_REG_MAP(v_hit.reg_id).size_bytes <= remaining;",
        "    end function;",
        "",
        "    -- The span covers the whole cell.",
        f"{spec_full_cell} is",
        "        variable v_base : natural;",
        "        variable v_end  : natural;",
        "    begin",
        "        v_base := to_integer(C_REG_MAP(reg_id).base_addr);",
        "        v_end := v_base + C_REG_MAP(reg_id).size_bytes;",
        "        return addr <= v_base and addr + span_length >= v_end;",
        "    end function;",
        "",
        "    -- Walks the span cell by cell; no hole, only whole cells.",
        f"{spec_span} is",
        "        variable v_cursor      : natural;",
        "        variable v_end         : natural;",
        "        variable v_hit         : t_reg_find_result;",
        "        variable v_entry       : t_reg_map_entry;",
        "        variable v_domain      : t_reg_commit_domain := COMMIT_NONE;",
        "        variable v_side_effect : boolean := false;",
        "    begin",
        "        if span_length = 0 or addr >= C_REG_WINDOW_BYTES",
        "            or span_length > C_REG_WINDOW_BYTES - addr then",
        "            return false;",
        "        end if;",
        "        v_cursor := addr;",
        "        v_end := addr + span_length;",
        "        for step in 0 to C_REG_COUNT-1 loop",
        "            exit when v_cursor >= v_end;",
        "            v_hit := reg_cell_start(v_cursor);",
        "            if not v_hit.found then",
        "                return false;",
        "            end if;",
        "            v_entry := C_REG_MAP(v_hit.reg_id);",
        "            if v_cursor + v_entry.size_bytes > v_end then",
        "                return false;",
        "            end if;",
        "            case kind is",
        "                when SPAN_GET =>",
        "                    if not C_REG_READABLE(v_hit.reg_id) then",
        "                        return false;",
        "                    end if;",
        "                when SPAN_SET =>",
        "                    if not C_REG_WRITABLE(v_hit.reg_id) then",
        "                        return false;",
        "                    end if;",
        "                    if step = 0 then",
        "                        v_domain := v_entry.commit_domain;",
        "                    elsif v_side_effect",
        "                        or v_entry.write_effect /= WRITE_NORMAL",
        "                        or v_entry.commit_domain /= v_domain then",
        "                        return false;",
        "                    end if;",
        "                    v_side_effect := v_side_effect",
        "                        or v_entry.write_effect /= WRITE_NORMAL;",
        "                when SPAN_TELEMETRY =>",
        "                    if not C_REG_TELEMETRY_READABLE(v_hit.reg_id) then",
        "                        return false;",
        "                    end if;",
        "            end case;",
        "            v_cursor := v_cursor + v_entry.size_bytes;",
        "        end loop;",
        "        return v_cursor = v_end;",
        "    end function;",
        "",
        f"{spec_get} is",
        "    begin",
        "        return reg_span_valid(addr, span_length, SPAN_GET);",
        "    end function;",
        "",
        f"{spec_set} is",
        "    begin",
        "        return reg_span_valid(addr, span_length, SPAN_SET);",
        "    end function;",
        "",
        f"{spec_telemetry_span} is",
        "    begin",
        "        return reg_span_valid(addr, span_length, SPAN_TELEMETRY);",
        "    end function;",
    ]
    if spec_mode:
        lines += [
            "",
            f"{spec_mode} is",
            "    begin",
            f"        return {mode_expr};",
            "    end function;",
        ]
    lines += ["", "end package body REG_ADDRESS_MAP_PKG;"]
    header = _vhdl_package_header(model, "REG_ADDRESS_MAP_PKG")
    return header + "\n".join(lines) + "\n"


def build_host_usage(model: NormalizedModel) -> dict[str, Any]:
    """Build the JSON ``host_usage`` section from the shared templates.

    Implements: MOD-GEN-016, MOD-GEN-017, MOD-GEN-019, MOD-GEN-020

    Keys: ``reg_addressing`` (REG_ADDRESSING_TEXT), ``no_burst_rules``
    (NO_BURST_RULES), ``get_reg_guarantee_note``, ``reset_start``
    (``_reset_start_text``), ``descriptor_setup``
    (``_descriptor_setup_text`` plus the two capacity booleans and the
    layout boolean), ``telemetry_reopen`` (TELEMETRY_REOPEN_TEXT),
    ``uncertain_recovery`` (UNCERTAIN_RECOVERY_TEXTS), ``general_behavior``
    (GENERAL_BEHAVIOR_TEXTS) and ``ram_payload`` (RAM_WORD_TYPE_TEXT). No
    Q/J/W or FSM information.

    Args:
        model: Normalized model.

    Returns:
        JSON ready mapping.
    """
    limits = model.service_limits
    # The full 64-byte setup and active readback needs both REG ceilings and a
    # hole-free descriptor span; the booleans are bound to the same model values
    # as the template text (communication_artifact_generator.md, ICD uretimi).
    set_capacity_met = limits.max_set_reg_bytes >= DESCRIPTOR_TABLE_BYTES
    get_capacity_met = limits.max_get_reg_bytes >= DESCRIPTOR_TABLE_BYTES
    return {
        "reg_addressing": REG_ADDRESSING_TEXT,
        "no_burst_rules": list(NO_BURST_RULES),
        "get_reg_guarantee_note": GET_REG_GUARANTEE_NOTE,
        "reset_start": _reset_start_text(model),
        "descriptor_setup": {
            "text": _descriptor_setup_text(model),
            "max_set_reg_bytes_sufficient": set_capacity_met,
            "max_get_reg_bytes_sufficient": get_capacity_met,
            "layout_hole_free_64": model.descriptor_layout.hole_free_64,
        },
        "telemetry_reopen": TELEMETRY_REOPEN_TEXT,
        "uncertain_recovery": list(UNCERTAIN_RECOVERY_TEXTS),
        "general_behavior": list(GENERAL_BEHAVIOR_TEXTS),
        "ram_payload": RAM_WORD_TYPE_TEXT,
    }


def emit_host_json(model: NormalizedModel) -> str:
    """Emit host_memory_map.json text.

    Implements: MOD-GEN-011, MOD-GEN-010, SUB-GEN-041, SUB-GEN-069, SUB-GEN-072, MOD-GEN-039

    Root keys in order: metadata, protocol, system, service_limits, regions,
    aliases, ram_blocks, registers, telemetry_descriptor, diagnostics,
    host_usage, with the fields of the Host JSON schema. Numbers are integers;
    reset and mask values are also canonical hex strings (``_hex_value``);
    commit_domain uses NONE/MODE/DESCRIPTOR; null telemetry_source_addr for
    non-telemetry cells; null event/status_bit for unbound slots; no ALGO
    address. Serialized deterministically with a trailing newline.

    Args:
        model: Normalized model.

    Returns:
        JSON text.
    """
    metadata = model.metadata
    crc = PROTOCOL_SPEC["crc"]
    layout = model.descriptor_layout

    def field_entry(field: FieldModel, width_bits: int) -> dict[str, Any]:
        """Serialize one normalized field with canonical hex mask and enum values.

        Args:
            field: Normalized field; its mask is relative to the cell value.
            width_bits: Width of the owning cell, fixing the mask_hex digits.

        Returns:
            JSON ready field mapping.
        """
        return {
            "name": field.name,
            "lsb": field.lsb,
            "width": field.width,
            "msb": field.msb,
            "mask": field.mask,
            "mask_hex": _hex_value(field.mask, width_bits),
            "description": field.description,
            "reserved": field.reserved,
            "enum_closed": field.enum_closed,
            "enum_values": [
                {"value_hex": _hex_value(value, field.width), "label": label}
                for value, label in field.enum_values
            ],
        }

    # Every numeric field is an integer; reset and mask values are also given as
    # canonical hex text because 64-bit decimals lose precision in IEEE754 double
    # consumers (communication_artifact_generator.md, Host JSON semasi).
    # commit_domain keeps the Python spelling NONE/MODE/DESCRIPTOR (Izinli
    # degerler); an empty fields tuple stays empty because the value is the whole
    # cell (Field modeli); telemetry_source_addr is null for non-telemetry cells.
    registers = [
        {
            "name": cell.name,
            "address": cell.address,
            "size_bytes": cell.size_bytes,
            "access": cell.access,
            "reset": cell.reset,
            "reset_hex": _hex_value(cell.reset, cell.width_bits),
            "role": cell.role,
            "read_shape": cell.read_shape,
            "write_shape": cell.write_shape,
            "read_effect": cell.read_effect,
            "write_effect": cell.write_effect,
            "commit_domain": cell.commit_domain,
            "description": cell.description,
            "fields": [field_entry(field, cell.width_bits) for field in cell.fields],
            "telemetry_allowed": cell.telemetry_readable,
            "telemetry_source_addr": (
                cell.telemetry_source_addr if cell.telemetry_readable else None
            ),
        }
        for cell in model.cells
    ]
    document = {
        "metadata": {
            "schema_version": model.schema_version,
            "protocol_version": ".".join(
                str(part) for part in metadata.protocol_version
            ),
            "map_revision": metadata.map_revision,
            "profile_name": metadata.profile_name,
            "config_hash": model.config_hash,
            "generator_version": model.generator_version,
            "production": model.production,
        },
        "protocol": {
            "header": list(PROTOCOL_SPEC["header"]),
            "directions": dict(PROTOCOL_SPEC["directions"]),
            "commands": dict(PROTOCOL_SPEC["commands"]),
            "commands_by_direction": {
                direction: list(names)
                for direction, names in PROTOCOL_SPEC["commands_by_direction"].items()
            },
            "field_sizes": dict(PROTOCOL_SPEC["field_sizes"]),
            "frame_overhead_bytes": PROTOCOL_SPEC["frame_overhead_bytes"],
            "crc": {
                "name": crc["name"],
                "poly": crc["poly"],
                "init": crc["init"],
                "refin": crc["refin"],
                "refout": crc["refout"],
                "xorout": crc["xorout"],
                "check_input_ascii": crc["check_input"].decode("ascii"),
                "check_value": crc["check_value"],
            },
            "byte_order": PROTOCOL_SPEC["byte_order"],
            "reg_region_code": PROTOCOL_SPEC["reg_region_code"],
            "reg_alias_code": PROTOCOL_SPEC["reg_alias_code"],
            "telemetry_region_code": PROTOCOL_SPEC["telemetry_region_code"],
            "telemetry_alias_code": PROTOCOL_SPEC["telemetry_alias_code"],
            "telemetry_offset": PROTOCOL_SPEC["telemetry_offset"],
        },
        "system": {
            "address_width": model.system.addr_width,
            "ram_access_granularity_bytes": RAM_WORD_BYTES,
            "telemetry_reg_base": model.system.telemetry_reg_base,
            "reg_map_size_bytes": model.system.reg_map_size_bytes,
            "max_telemetry_payload_bytes": model.system.max_telemetry_payload_bytes,
        },
        "service_limits": asdict(model.service_limits),
        "regions": [
            {"name": region.name, "code_ascii": region.code, "code": ord(region.code)}
            for region in model.regions
        ],
        "aliases": [
            {
                "name": alias.name,
                "code_ascii": alias.code,
                "code": ord(alias.code),
                "word_count": alias.word_count,
                "size_bytes": alias.size_bytes,
            }
            for alias in model.aliases
        ],
        # Only the COMM byte base is published; ALGO word bases stay internal
        # (Model olusturma, Flat ram_blocks).
        "ram_blocks": [
            {
                "region": block.region_name,
                "alias": block.alias_name,
                "telemetry_source_base": block.telemetry_source_base,
                "size_bytes": block.size_bytes,
            }
            for block in model.ram_blocks
        ],
        "registers": registers,
        "telemetry_descriptor": {
            "base": layout.base,
            "stride": layout.stride,
            "count": layout.count,
            "size_bytes": layout.size_bytes,
            "fields": [field_entry(f, 8 * layout.size_bytes) for f in layout.fields],
        },
        "diagnostics": [
            {
                "slot": slot.slot,
                "name": slot.name,
                "address": slot.address,
                "event": slot.event,
                "status_bit": slot.status_bit,
                "source_description": slot.source_description,
            }
            for slot in model.diagnostics
        ],
        "host_usage": build_host_usage(model),
    }
    # Insertion order fixes the root key order and the serialization is
    # deterministic for the same effective config (Determinizm ve yayinlama).
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def build_icd_content(
    model: NormalizedModel, examples: tuple[ExampleRecord, ...]
) -> IcdContent:
    """Build the format independent ICD content from the model and examples.

    Implements: SUB-GEN-021, MOD-GEN-002, SUB-GEN-039, ICD-R001, ICD-R002, ICD-R003, ICD-R004, MOD-GEN-016, MOD-GEN-017, MOD-GEN-019, MOD-GEN-020, SUB-GEN-069

    Produces word_sections (WORD_SECTION_TITLES) and excel_sheets
    (EXCEL_SHEET_NAMES) with packet writing and decoding content only (no RTL
    port, FSM, internal header, Q/J/W or scheduler state), ASCII tables,
    version, four service maxima, register and field catalogue with effects
    and resets, telemetry sources, examples, CRC, profile match warning,
    OPAQUE_PAYLOAD_TEXT for RAM data, WHOLE_CELL_VALUE_TEXT for empty-field
    cells and the shared usage templates in every required place. Reset start,
    descriptor setup and not-applicable texts come only from
    ``_reset_start_text``, ``_descriptor_setup_text`` and
    ``_format_not_applicable``; frames use ``_format_hex_bytes``. DEMO content
    is marked with DEMO_MARK. Change note derives from map_revision,
    profile_name, protocol_version, config_hash and generator_version.

    Args:
        model: Normalized model.
        examples: Records from ``build_examples``.

    Returns:
        ICD content.
    """
    spec = PROTOCOL_SPEC
    limits = model.service_limits
    system = model.system
    metadata = model.metadata
    major, minor, patch = metadata.protocol_version
    version_text = f"{major}.{minor}.{patch}"
    version_word_hex = _hex_value(model.version_word, 32)
    status_text = DEMO_MARK if model.demo else "Üretim"
    # DEMO content carries the DEMO mark in the title and on top of every section
    # so that no DEMO value can be read as production data (icd_content_spec.md,
    # Cikti ve yayin kurallari; source_of_truth_ve_artifact_uretimi.md, --demo).
    lead = (DEMO_MARK,) if model.demo else ()
    title = f"Host-FPGA ICD - {metadata.profile_name}"
    if model.demo:
        title = f"{title} ({DEMO_MARK})"

    def section(
        key: str,
        paragraphs: tuple[str, ...],
        tables: tuple[IcdTable, ...] = (),
        example_ids: tuple[str, ...] = (),
    ) -> IcdSection:
        """Build one section with the DEMO lead paragraph when needed.

        Args:
            key: Word section title or Excel sheet name.
            paragraphs: Paragraph texts.
            tables: Tables of the section.
            example_ids: Example cards placed in the section.

        Returns:
            The section.
        """
        return IcdSection(
            key=key,
            title=key,
            paragraphs=(*lead, *paragraphs),
            tables=tables,
            example_ids=example_ids,
        )

    cover_fields = (
        ("Belge", WORD_COVER_SUBTITLE),
        (COVER_LABEL_PROFILE, metadata.profile_name),
        (COVER_LABEL_MAP_REVISION, metadata.map_revision),
        ("Protokol sürümü", version_text),
        ("VERSION_WORD", version_word_hex),
        ("config_hash", model.config_hash),
        ("Generator sürümü", model.generator_version),
        ("JSON şema sürümü", model.schema_version),
        ("Durum", status_text),
    )
    # The change note is a fixed-format release summary derived only from the
    # metadata and the model; there is no free-text input (ICD uretimi).
    change_note = (
        f"Yayın özeti: map_revision {metadata.map_revision}; profile_name "
        f"{metadata.profile_name}; protocol_version {version_text}; config_hash "
        f"{model.config_hash}; generator_version {model.generator_version}"
    )

    # Shared usage templates; numeric values are bound from the model so that the
    # narrative never becomes a second source (ICD uretimi, Ortak aciklama sablonu).
    reset_text = _reset_start_text(model)
    telemetry_block = (_descriptor_setup_text(model), TELEMETRY_REOPEN_TEXT)
    usage_block = (
        *GENERAL_BEHAVIOR_TEXTS,
        REG_ADDRESSING_TEXT,
        *NO_BURST_RULES,
        GET_REG_GUARANTEE_NOTE,
        reset_text,
        *telemetry_block,
        *UNCERTAIN_RECOVERY_TEXTS,
    )

    limit_values = (
        ("max_set_ram_bytes", limits.max_set_ram_bytes),
        ("max_get_ram_bytes", limits.max_get_ram_bytes),
        ("max_set_reg_bytes", limits.max_set_reg_bytes),
        ("max_get_reg_bytes", limits.max_get_reg_bytes),
        ("max_telemetry_payload_bytes", system.max_telemetry_payload_bytes),
    )
    limit_texts = tuple(f"{name}: {value} byte" for name, value in limit_values)
    limits_table = IcdTable(
        title="Servis tavanları ve telemetry payload tavanı",
        columns=("Ad", "Değer (byte)"),
        rows=limit_values,
    )
    uart = spec["uart"]
    uart_table = IcdTable(
        title="Seri bağlantı ayarları",
        columns=("Ayar", "Değer"),
        rows=(
            ("Baud", uart["baud"]),
            ("Data bit", uart["data_bits"]),
            ("Parity", uart["parity"]),
            ("Stop bit", uart["stop_bits"]),
            ("Bit sırası", uart["bit_order"]),
        ),
    )

    directions = spec["directions"]
    commands = spec["commands"]
    host_dir_hex = _hex_value(directions["HOST_TO_FPGA"], 8)
    fpga_dir_hex = _hex_value(directions["FPGA_TO_HOST"], 8)
    get_reg_hex = _hex_value(commands["GET_REG"], 8)
    tel_cmd_hex = _hex_value(commands["TELEMETRY"], 8)
    reg_region_hex = _hex_value(spec["reg_region_code"], 8)
    reg_alias_hex = _hex_value(spec["reg_alias_code"], 8)
    tel_region_hex = _hex_value(spec["telemetry_region_code"], 8)
    tel_alias_hex = _hex_value(spec["telemetry_alias_code"], 8)
    tel_offset_hex = _hex_value(spec["telemetry_offset"], 16)

    version_cell = next(
        (cell for cell in model.cells if cell.role == "PROTOCOL_VERSION"), None
    )
    start_texts = [
        "Bu belge host ile FPGA arasındaki seri paket arayüzünü paket yazma ve "
        "çözme bilgisiyle tek başına tanımlar.",
    ]
    if version_cell is not None:
        start_texts.append(
            "İlk işlem olarak PROTOCOL_VERSION cell'i GET_REG ile okunur: "
            f"DIRECTION {host_dir_hex}, CMD {get_reg_hex}, REGION {reg_region_hex}, "
            f"ALIAS {reg_alias_hex}, OFFSET {_hex_value(version_cell.address, 16)}, "
            f"LENGTH {version_cell.size_bytes}. Beklenen yanıt payload'ı "
            f"VERSION_WORD {version_word_hex} (protokol sürümü {version_text}) "
            "değeridir. Bu okuma max_get_reg_bytes >= 4 gerektirir."
        )
    start_texts.extend(
        (*GENERAL_BEHAVIOR_TEXTS, REG_ADDRESSING_TEXT, PROFILE_MATCH_WARNING)
    )
    start_texts.extend(limit_texts)
    start_paragraphs = tuple(start_texts)
    # Repetitions of the PROTOCOL_VERSION read in the start part reuse the same
    # example records (Ornek kapasite tablosu: baslangic dahil tekrarlar).
    start_ids = tuple(
        record.example_id
        for record in examples
        if "PROTOCOL_VERSION" in f"{record.example_id} {record.operation}".upper()
        and not record.negative
    )
    all_ids = tuple(record.example_id for record in examples)

    sizes = spec["field_sizes"]
    crc_spec = spec["crc"]
    crc_name = crc_spec["name"]
    overhead = spec["frame_overhead_bytes"]
    header_hex = _format_hex_bytes(bytes(spec["header"]))
    field_texts = {
        "HEADER": f"Sabit başlık: {header_hex}.",
        "DIRECTION": f"HOST_TO_FPGA {host_dir_hex}, FPGA_TO_HOST {fpga_dir_hex}.",
        "CMD": "Komut kodu; komut tablosuna bakınız.",
        "REGION": (
            "RAM işleminde region ASCII kodu; REG işleminde "
            f"{reg_region_hex}, telemetry'de {tel_region_hex}."
        ),
        "ALIAS": (
            "RAM işleminde alias ASCII kodu; REG işleminde "
            f"{reg_alias_hex}, telemetry'de {tel_alias_hex}."
        ),
        "OFFSET": (
            "Big-endian 16-bit; RAM işleminde alias başından byte offset'i, REG "
            f"işleminde native register adresi, telemetry'de {tel_offset_hex}."
        ),
        "LENGTH": "Big-endian 16-bit byte sayısı.",
    }
    # Byte indexes follow the PROTOCOL_SPEC field sizes in wire order; PAYLOAD
    # and CRC follow LENGTH (packet_and_command_spec.md, crc_and_examples_spec.md).
    frame_rows: list[tuple[str | int, ...]] = []
    cursor = 0
    for field_name, text in field_texts.items():
        size = sizes[field_name]
        frame_rows.append((f"{cursor}..{cursor + size - 1}", field_name, size, text))
        cursor += size
    frame_rows.append(
        (
            f"{cursor}..{cursor}+LENGTH-1",
            "PAYLOAD",
            "LENGTH",
            "GET isteğinde yoktur; SET isteğinde, GET yanıtında ve telemetry'de "
            "LENGTH byte'tır.",
        )
    )
    frame_rows.append(
        ("son 2 byte", "CRC", sizes["CRC"], f"{crc_name}, big-endian (önce MSB).")
    )
    frame_table = IcdTable(
        title="Frame alanları",
        columns=("Byte index", "Alan", "Boy (byte)", "Açıklama"),
        rows=tuple(frame_rows),
    )
    example_word = EXAMPLE_RAM_WORD.to_bytes(RAM_WORD_BYTES, "big")
    frame_texts = (
        f"Frame boyu {overhead} + payload byte sayısıdır.",
        "Çok byte'lık alanlar big-endian (önce en anlamlı byte) gönderilir.",
        f"64-bit RAM word'ü {_hex_value(EXAMPLE_RAM_WORD, 64)} payload'da "
        f"{_format_hex_bytes(example_word)} byte sırasıyla taşınır.",
    )

    command_rows: list[tuple[str | int, ...]] = []
    for name, code in commands.items():
        allowed: list[str] = []
        for direction_name, names in spec["commands_by_direction"].items():
            if name in names:
                allowed.append(direction_name)
        if name.startswith("SET_"):
            rule = f"İstek payload'ı LENGTH byte'tır. {SET_RESPONSE_TEXT}"
        elif name.startswith("GET_"):
            rule = (
                "İstekte payload yoktur ve LENGTH istenen byte sayısıdır; yanıt "
                "payload'ı LENGTH byte'tır."
            )
        else:
            rule = "FPGA tarafından gönderilir; payload LENGTH byte'tır."
        command_rows.append((name, _hex_value(code, 8), ", ".join(allowed), rule))
    command_table = IcdTable(
        title="Komutlar",
        columns=("Komut", "CMD", "Yön", "Payload ve LENGTH"),
        rows=tuple(command_rows),
    )
    # DOC-R001: the two REG capacity conditions and the descriptor layout
    # condition must also be stated in the commands table section; the text is
    # filled from the same model as every other repetition.
    command_texts = (
        SET_RESPONSE_TEXT,
        f"{SET_NOTE_TEXT}.",
        GENERAL_BEHAVIOR_TEXTS[1],
        REG_ADDRESSING_TEXT,
        _descriptor_setup_text(model),
    )

    check_input = crc_spec["check_input"].decode("ascii")
    check_value_hex = _hex_value(crc_spec["check_value"], 16)
    crc_table = IcdTable(
        title="CRC parametreleri",
        columns=("Parametre", "Değer"),
        rows=(
            ("Algoritma", crc_name),
            ("poly", _hex_value(crc_spec["poly"], 16)),
            ("init", _hex_value(crc_spec["init"], 16)),
            ("refin", "true" if crc_spec["refin"] else "false"),
            ("refout", "true" if crc_spec["refout"] else "false"),
            ("xorout", _hex_value(crc_spec["xorout"], 16)),
        ),
    )
    crc_texts = (
        "CRC girdisi DIRECTION byte'ından son payload byte'ına kadardır; HEADER ve "
        "CRC byte'ları hariçtir.",
        "CRC sonucu frame sonuna big-endian (önce MSB) eklenir.",
        f"Standart vektör: ASCII {check_input} → {check_value_hex}.",
    )

    region_table = IcdTable(
        title="Region ASCII tablosu",
        columns=("Sıra", "Region", "ASCII", "Hex", "Base (COMM byte)"),
        rows=tuple(
            (
                region.index,
                region.name,
                region.code,
                _hex_value(ord(region.code), 8),
                _hex_value(region.base_bytes, 16),
            )
            for region in model.regions
        ),
    )
    alias_table = IcdTable(
        title="Alias ASCII tablosu",
        columns=(
            "Sıra",
            "Alias",
            "ASCII",
            "Hex",
            "word_count",
            "Boy (byte)",
            "Region içi offset",
        ),
        rows=tuple(
            (
                alias.index,
                alias.name,
                alias.code,
                _hex_value(ord(alias.code), 8),
                alias.word_count,
                alias.size_bytes,
                _hex_value(alias.offset_bytes, 16),
            )
            for alias in model.aliases
        ),
    )
    block_table = IcdTable(
        title="RAM blokları",
        columns=(
            "Region",
            "Alias",
            "Region kodu",
            "Alias kodu",
            "Base (COMM byte)",
            "Boy (byte)",
            "Telemetry SOURCE",
        ),
        rows=tuple(
            (
                block.region_name,
                block.alias_name,
                block.region_code,
                block.alias_code,
                _hex_value(block.base, 16),
                block.size_bytes,
                _hex_value(block.telemetry_source_base, 16),
            )
            for block in model.ram_blocks
        ),
    )
    ram_texts = (
        OPAQUE_PAYLOAD_TEXT,
        RAM_WORD_TYPE_TEXT,
        "RAM işleminde REGION ve ALIAS ASCII kodları bloğu seçer; OFFSET ve LENGTH "
        "bu blok içindeki byte değerleridir.",
        f"Her region {model.region_size_bytes} byte'tır; toplam RAM "
        f"{model.total_ram_size_bytes} byte'tır.",
    )

    register_table = IcdTable(
        title="Register kataloğu",
        columns=(
            "Register",
            "Native adres",
            "Boy (byte)",
            "Erişim",
            "Rol",
            "Okuma etkisi",
            "Yazma etkisi",
            "Commit domain",
            "Reset",
            "WRITE_MASK",
            "RESERVED_MASK",
            "Telemetry SOURCE",
            "Açıklama",
        ),
        rows=tuple(
            (
                cell.name,
                _hex_value(cell.address, 16),
                cell.size_bytes,
                cell.access,
                cell.role,
                cell.read_effect,
                cell.write_effect,
                cell.commit_domain,
                _hex_value(cell.reset, cell.width_bits),
                _hex_value(cell.write_mask, cell.width_bits),
                _hex_value(cell.reserved_mask, cell.width_bits),
                (
                    "-"
                    if cell.telemetry_source_addr is None
                    else _hex_value(cell.telemetry_source_addr, 16)
                ),
                cell.description,
            )
            for cell in model.cells
        ),
    )
    register_texts = (
        REG_ADDRESSING_TEXT,
        reset_text,
        "Register'lar yalnız tam cell olarak okunur ve yazılır (FULL_CELL_ONLY).",
        "Okuma etkisi CLEAR olan register okunduğunda temizlenir; yazma etkisi "
        "COMMAND olan register yazıldığında komutu tetikler ve kalıcı değer "
        "saklamaz; W1C register'da 1 yazılan bitler temizlenir.",
        "Reserved bitler 0 okunur; yazılan değer yok sayılır.",
        "Kapalı enum taşıyan field'a listede olmayan değer yazılırsa yazma reddedilir.",
    )
    # Cells without fields are whole-cell values; no synthetic field or unnamed
    # bit meaning is produced (Field modeli, SUB-GEN-069).
    field_rows: list[tuple[str | int, ...]] = []
    for cell in model.cells:
        if not cell.fields:
            field_rows.append(
                (
                    cell.name,
                    "-",
                    f"{cell.width_bits - 1}:0",
                    cell.width_bits,
                    "-",
                    "Hayır",
                    "-",
                    WHOLE_CELL_VALUE_TEXT,
                )
            )
            continue
        for field in cell.fields:
            enum_text = "-"
            if field.enum_values:
                labels = ", ".join(
                    f"{value}={label}" for value, label in field.enum_values
                )
                kind = "kapalı" if field.enum_closed else "etiket sözlüğü"
                enum_text = f"{labels} ({kind})"
            field_rows.append(
                (
                    cell.name,
                    field.name,
                    f"{field.msb}:{field.lsb}",
                    field.width,
                    _hex_value(field.mask, cell.width_bits),
                    "Evet" if field.reserved else "Hayır",
                    enum_text,
                    field.description,
                )
            )
    field_columns = (
        "Register",
        "Field",
        "Bit (msb:lsb)",
        "Genişlik",
        "Mask",
        "Reserved",
        "Enum",
        "Açıklama",
    )
    field_table = IcdTable(
        title="Bit alanları", columns=field_columns, rows=tuple(field_rows)
    )

    descriptor = model.descriptor_layout
    descriptor_bits = 8 * descriptor.size_bytes
    descriptor_table = IcdTable(
        title="Descriptor yerleşimi",
        columns=(
            "Base",
            "Stride (byte)",
            "Slot sayısı",
            "Slot boyu (byte)",
            "Tek 64 byte'lık span",
        ),
        rows=(
            (
                _hex_value(descriptor.base, 16),
                descriptor.stride,
                descriptor.count,
                descriptor.size_bytes,
                LAYOUT_STATE_OK if descriptor.hole_free_64 else LAYOUT_STATE_FAIL,
            ),
        ),
    )
    descriptor_field_table = IcdTable(
        title="Descriptor alanları",
        columns=("Field", "Bit (msb:lsb)", "Genişlik", "Mask", "Reserved", "Açıklama"),
        rows=tuple(
            (
                field.name,
                f"{field.msb}:{field.lsb}",
                field.width,
                _hex_value(field.mask, descriptor_bits),
                "Evet" if field.reserved else "Hayır",
                field.description,
            )
            for field in descriptor.fields
        ),
    )
    # Telemetry SOURCE addresses: RAM blocks use the COMM byte base, REG cells use
    # native address + telemetry_reg_base (Kabul olcutleri, Adresler).
    source_rows: list[tuple[str | int, ...]] = []
    for block in model.ram_blocks:
        source_rows.append(
            (
                "RAM",
                f"{block.region_name}/{block.alias_name}",
                _hex_value(block.telemetry_source_base, 16),
                block.size_bytes,
            )
        )
    for cell in model.cells:
        if cell.telemetry_readable and cell.telemetry_source_addr is not None:
            source_rows.append(
                (
                    "REG",
                    cell.name,
                    _hex_value(cell.telemetry_source_addr, 16),
                    cell.size_bytes,
                )
            )
    source_table = IcdTable(
        title="Telemetry kaynakları",
        columns=("Tür", "Kaynak", "Telemetry SOURCE", "Boy (byte)"),
        rows=tuple(source_rows),
    )
    telemetry_texts = (
        f"Telemetry frame'i FPGA_TO_HOST ({fpga_dir_hex}) yönünde CMD {tel_cmd_hex} "
        f"ile gelir; REGION {tel_region_hex}, ALIAS {tel_alias_hex}, OFFSET "
        f"{tel_offset_hex} değerlerini taşır.",
        f"max_telemetry_payload_bytes: {system.max_telemetry_payload_bytes} byte",
        "Descriptor SOURCE alanı telemetry kaynak adresidir: RAM kaynağında COMM "
        "byte adresi, REG kaynağında native adres + "
        f"{_hex_value(system.telemetry_reg_base, 16)}.",
        *telemetry_block,
    )

    diag = model.diagnostic_layout
    diagnostic_table = IcdTable(
        title="Diagnostic slotları",
        columns=(
            "Slot",
            "Ad",
            "Native adres",
            "Olay",
            "ERROR_STATUS biti",
            "Açıklama",
        ),
        rows=tuple(
            (
                slot.slot,
                slot.name,
                _hex_value(slot.address, 16),
                "-" if slot.event is None else slot.event,
                "-" if slot.status_bit is None else slot.status_bit,
                slot.source_description,
            )
            for slot in model.diagnostics
        ),
    )
    diagnostic_texts = (
        f"Diagnostic slotları native {_hex_value(diag.base, 16)} adresinden "
        f"başlar; stride {diag.stride} byte, slot boyu {diag.size_bytes} byte, "
        f"{diag.count} slot.",
        "Olayı olmayan slot reserved'dır ve bağlı sayaç olayı taşımaz.",
        "ERROR_STATUS biti sütunu olayın ERROR_STATUS register'ındaki bitini gösterir.",
    )

    frame_columns = ("Byte index", "Alan", "Hex")
    example_rows: list[tuple[str | int, ...]] = []
    frame_tables: list[IcdTable] = []
    for record in examples:
        request_hex = "-"
        response_hex = "-"
        if record.not_applicable is not None:
            # An inapplicable branch keeps its card and shows the record instead
            # of any frame hex (crc_and_examples_spec.md, Tam hex uygulanabilirlik).
            status = _format_not_applicable(record.not_applicable)
        else:
            status = "Geçersiz örnek" if record.negative else "Geçerli örnek"
            if record.request is not None:
                request_hex = _format_hex_bytes(record.request)
                frame_tables.append(
                    IcdTable(
                        title=f"{record.example_id} istek alanları",
                        columns=frame_columns,
                        rows=_frame_field_rows(record.request),
                    )
                )
            if record.response is not None:
                response_hex = _format_hex_bytes(record.response)
                frame_tables.append(
                    IcdTable(
                        title=f"{record.example_id} yanıt alanları",
                        columns=frame_columns,
                        rows=_frame_field_rows(record.response),
                    )
                )
        example_rows.append(
            (
                record.example_id,
                record.operation,
                status,
                request_hex,
                response_hex,
                record.expected_effect,
            )
        )
    example_table = IcdTable(
        title="Örnek özeti",
        columns=("Örnek", "İşlem", "Durum", "İstek hex", "Yanıt hex", "Beklenen etki"),
        rows=tuple(example_rows),
    )
    example_tables = (example_table, *frame_tables)
    example_texts = (
        "Profilin karşılamadığı örneklerde frame hex'i yerine "
        f"'{NOT_APPLICABLE_TEXT}' kaydı verilir; GET isteği ve yanıtı birlikte "
        "bastırılır.",
        "Geçersiz örneklerin CRC'si doğrudur; CRC hatası ayrı bir örnektir.",
        SET_RESPONSE_TEXT,
    )

    release_table = IcdTable(
        title="Yayın kimliği", columns=("Alan", "Değer"), rows=cover_fields
    )
    release_texts = (change_note, OPAQUE_PAYLOAD_TEXT, PROFILE_MATCH_WARNING)

    # Word sections follow WORD_SECTION_TITLES; the usage templates are placed
    # in the timeout section (word_icd_template_spec.md, bolum duzeni).
    titles = WORD_SECTION_TITLES
    word_sections = (
        section(titles[0], start_paragraphs, (uart_table, limits_table), start_ids),
        section(titles[1], frame_texts, (frame_table,)),
        section(titles[2], command_texts, (command_table,)),
        section(titles[3], crc_texts, (crc_table,)),
        section(titles[4], ram_texts, (region_table, alias_table, block_table)),
        section(titles[5], register_texts, (register_table, field_table)),
        section(
            titles[6],
            telemetry_texts,
            (descriptor_table, descriptor_field_table, source_table),
        ),
        section(titles[7], diagnostic_texts, (diagnostic_table,)),
        section(titles[WORD_TIMEOUT_SECTION_INDEX], usage_block),
        section(titles[9], example_texts, example_tables, all_ids),
        section(titles[10], release_texts, (release_table,)),
    )
    # Excel sheets follow EXCEL_SHEET_NAMES; every workbook is self-sufficient and
    # KULLANIM carries the usage templates (excel_icd_template_spec.md).
    sheet_parts: tuple[
        tuple[tuple[str, ...], tuple[IcdTable, ...], tuple[str, ...]], ...
    ] = (
        (
            (*start_paragraphs, change_note),
            (release_table, uart_table, limits_table),
            start_ids,
        ),
        (frame_texts, (frame_table,), ()),
        (command_texts, (command_table,), ()),
        (ram_texts, (region_table, alias_table, block_table), ()),
        (register_texts, (register_table,), ()),
        ((WHOLE_CELL_VALUE_TEXT,), (field_table,), ()),
        (telemetry_texts, (descriptor_table, descriptor_field_table), ()),
        (telemetry_texts[2:3], (source_table,), ()),
        (diagnostic_texts, (diagnostic_table,), ()),
        (example_texts, example_tables, all_ids),
        (crc_texts, (crc_table,), ()),
        (usage_block, (), ()),
    )
    excel_sheets = tuple(
        section(name, paragraphs, tables, ids)
        for name, (paragraphs, tables, ids) in zip(
            EXCEL_SHEET_NAMES, sheet_parts, strict=True
        )
    )
    return IcdContent(
        production=model.production,
        title=title,
        cover_fields=cover_fields,
        change_note=change_note,
        word_sections=word_sections,
        excel_sheets=excel_sheets,
        examples=examples,
        usage_texts=usage_block,
    )


def emit_docx(content: IcdContent, path: Path) -> None:
    """Write the Word ICD.

    Implements: MOD-GEN-021, DOC-R001, DOC-R002, DOC-R003, DOC-R004, DOC-R005

    Uses python-docx via ``_load_office_module``. A4 portrait, margins 20 mm
    left/right and 18 mm top/bottom; Aptos or Calibri 11 pt, spacing 1.10,
    6 pt after; real Heading 1/2/3 styles (18/14/11 pt); updatable TOC field;
    cover with WORD_COVER_SUBTITLE, cover fields and ``_cover_date``; footer
    ``Profil • Revizyon • Sayfa X / Y``; header rows WORD_PRIMARY_COLOR with
    white bold text repeated per page, rows not split; hex in Consolas 9.5 pt,
    16 bytes per line; 64-bit values as 16 hex digits; example cards in the
    specified order with SET_RESPONSE_TEXT and SET_NOTE_TEXT.

    Args:
        content: ICD content.
        path: Target file path inside the staging directory.

    Raises:
        EmitterError: If the dependency is missing or writing fails.
    """
    docx = _load_office_module("docx", "docx")
    shared = _load_office_module("docx.shared", "docx")
    oxml = _load_office_module("docx.oxml", "docx")
    oxml_ns = _load_office_module("docx.oxml.ns", "docx")
    section_enum = _load_office_module("docx.enum.section", "docx")
    where = str(path)
    # Hex values and byte sequences use Consolas 9.5 pt and large packet examples
    # are split into lines of 16 bytes (word_icd_template_spec.md, Sayfa,
    # tipografi ve gorunum).
    hex_pattern = re.compile(r"^(?:0x[0-9A-Fa-f]+|[0-9A-F]{2}(?: [0-9A-F]{2})*)$")
    bytes_per_line = 16
    # SET requests produce no ACK; their cards carry the fixed answer and note
    # texts (word_icd_template_spec.md, Islem kartlari ve ornekler). CMD follows
    # HEADER and DIRECTION in the frame (packet_and_command_spec.md).
    set_commands = (
        PROTOCOL_SPEC["commands"]["SET_RAM"],
        PROTOCOL_SPEC["commands"]["SET_REG"],
    )
    field_sizes = PROTOCOL_SPEC["field_sizes"]
    cmd_index = field_sizes["HEADER"] + field_sizes["DIRECTION"]
    examples = {example.example_id: example for example in content.examples}
    cover = dict(content.cover_fields)
    # The footer shows the real profile name and map revision of the model
    # (word_icd_template_spec.md, footer "Profil - Revizyon - Sayfa X / Y").
    profile = cover[COVER_LABEL_PROFILE]
    revision = cover[COVER_LABEL_MAP_REVISION]

    def qn_element(tag: str, **attributes: str) -> Any:
        """Create an OOXML element with ``w:`` namespaced attributes.

        Args:
            tag: Prefixed tag such as ``w:shd``.
            **attributes: Attribute names without the ``w`` prefix and values.

        Returns:
            The new element.
        """
        element = oxml.OxmlElement(tag)
        for name, value in attributes.items():
            element.set(oxml_ns.qn(f"w:{name}"), value)
        return element

    def add_field(paragraph: Any, instruction: str, placeholder: str = "") -> None:
        """Append an updatable Word field (PAGE, NUMPAGES, TOC) to a paragraph.

        Args:
            paragraph: Target paragraph.
            instruction: Field instruction text.
            placeholder: Result text shown until Word updates the field.
        """
        code = oxml.OxmlElement("w:instrText")
        code.set(oxml_ns.qn("xml:space"), "preserve")
        code.text = instruction
        run_element = paragraph.add_run()._r
        run_element.append(qn_element("w:fldChar", fldCharType="begin"))
        run_element.append(code)
        run_element.append(qn_element("w:fldChar", fldCharType="separate"))
        if placeholder:
            result = oxml.OxmlElement("w:t")
            result.text = placeholder
            run_element.append(result)
        run_element.append(qn_element("w:fldChar", fldCharType="end"))

    def shade(properties: Any, color: str) -> None:
        """Add a solid background fill to cell or paragraph properties.

        Args:
            properties: ``w:tcPr`` or ``w:pPr`` element.
            color: Hex RGB fill color.
        """
        properties.append(qn_element("w:shd", val="clear", color="auto", fill=color))

    def hex_run(paragraph: Any, text: str) -> None:
        """Append a run in the hex font.

        Args:
            paragraph: Target paragraph.
            text: Hex text.
        """
        run = paragraph.add_run(text)
        run.font.name = "Consolas"
        run.font.size = shared.Pt(9.5)

    def add_label(text: str) -> None:
        """Add a bold label paragraph.

        Args:
            text: Label text.
        """
        document.add_paragraph().add_run(text).bold = True

    def add_note(text: str, color: str) -> None:
        """Add a shaded note or warning paragraph.

        Args:
            text: Note text.
            color: Background color.
        """
        paragraph = document.add_paragraph(text)
        shade(paragraph._p.get_or_add_pPr(), color)

    def add_table(columns: Sequence[str], rows: Sequence[Sequence[str | int]]) -> None:
        """Add a table with a repeated navy header row and rows kept on one page.

        Args:
            columns: Column headers.
            rows: Cell values; hex strings get the hex font.
        """
        table = document.add_table(rows=1, cols=len(columns))
        table.style = "Table Grid"
        header = table.rows[0]
        for cell, title in zip(header.cells, columns, strict=True):
            run = cell.paragraphs[0].add_run(str(title))
            run.bold = True
            run.font.color.rgb = shared.RGBColor(0xFF, 0xFF, 0xFF)
            shade(cell._tc.get_or_add_tcPr(), WORD_PRIMARY_COLOR)
        header._tr.get_or_add_trPr().append(qn_element("w:tblHeader", val="true"))
        for values in rows:
            for cell, value in zip(table.add_row().cells, values, strict=False):
                text = str(value)
                if isinstance(value, str) and hex_pattern.match(text):
                    hex_run(cell.paragraphs[0], text)
                else:
                    cell.paragraphs[0].add_run(text)
        for row in table.rows:
            row._tr.get_or_add_trPr().append(qn_element("w:cantSplit", val="true"))

    def add_frame(label: str, frame: bytes) -> None:
        """Add a full frame as hex lines of 16 bytes.

        Args:
            label: Label shown above the frame.
            frame: Encoded frame including the CRC.
        """
        add_label(label)
        for start in range(0, len(frame), bytes_per_line):
            chunk = frame[start : start + bytes_per_line]
            hex_run(document.add_paragraph(), _format_hex_bytes(chunk))

    def add_card(example: ExampleRecord) -> None:
        """Add one example card with its items in the template order.

        Args:
            example: Example record.
        """
        document.add_heading(f"{example.example_id}: {example.operation}", level=2)
        add_label("Amaç")
        document.add_paragraph(example.purpose)
        add_label("Önkoşullar")
        document.add_paragraph(example.preconditions)
        add_label("Kullanıcı seçimleri")
        add_table(("Seçim", "Değer"), example.user_choices)
        request = example.request
        is_set = (
            request is not None
            and not example.negative
            and len(request) > cmd_index
            and request[cmd_index] in set_commands
        )
        if example.not_applicable is not None:
            # The card is kept; the record replaces every hex item and neither the
            # request nor the response is shown (Islem kartlari ve ornekler).
            record = _format_not_applicable(example.not_applicable)
            add_note(record, WORD_WARNING_COLOR)
        else:
            add_label("Byte alan tablosu")
            for frame in (request, example.response):
                if frame is not None:
                    add_table(("Byte index", "Alan", "Hex"), _frame_field_rows(frame))
            if request is not None:
                add_frame("CRC dahil tam request hex'i", request)
            add_label("CRC kapsamı")
            for scope_text in _example_crc_scopes(example):
                document.add_paragraph(scope_text)
            add_label("Beklenen response veya etki")
            if example.response is not None:
                add_frame("CRC dahil tam response hex'i", example.response)
            elif is_set:
                document.add_paragraph(SET_RESPONSE_TEXT)
            if example.expected_effect:
                document.add_paragraph(example.expected_effect)
        if is_set or example.warning:
            add_label("Uyarı")
        if is_set:
            add_note(SET_NOTE_TEXT, WORD_SECONDARY_COLOR)
        if example.warning:
            add_note(example.warning, WORD_WARNING_COLOR)

    try:
        document = docx.Document()
        # Normal text Calibri 11 pt, line spacing 1.10, 6 pt after; real heading
        # styles H1 18 pt bold, H2 14 pt, H3 11 pt bold (Sayfa, tipografi).
        normal = document.styles["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = shared.Pt(11)
        normal.paragraph_format.line_spacing = 1.10
        normal.paragraph_format.space_after = shared.Pt(6)
        heading_sizes = (("Heading 1", 18), ("Heading 2", 14), ("Heading 3", 11))
        for style_name, size in heading_sizes:
            heading = document.styles[style_name]
            heading.font.name = "Calibri"
            heading.font.size = shared.Pt(size)
            heading.font.bold = True
            heading.font.color.rgb = shared.RGBColor.from_string(WORD_PRIMARY_COLOR)
        # A4 portrait, 20 mm left/right and 18 mm top/bottom margins; footer
        # "Profil - Revizyon - Sayfa X / Y" with PAGE and NUMPAGES fields.
        for page in document.sections:
            page.orientation = section_enum.WD_ORIENT.PORTRAIT
            page.page_width = shared.Mm(210)
            page.page_height = shared.Mm(297)
            page.left_margin = shared.Mm(20)
            page.right_margin = shared.Mm(20)
            page.top_margin = shared.Mm(18)
            page.bottom_margin = shared.Mm(18)
            footer = page.footer.paragraphs[0]
            footer.add_run(f"{profile} • {revision} • Sayfa ")
            add_field(footer, "PAGE")
            footer.add_run(" / ")
            add_field(footer, "NUMPAGES")
            if not content.production:
                page.header.paragraphs[0].add_run(DEMO_MARK).bold = True
        title = document.add_paragraph().add_run(content.title)
        title.bold = True
        title.font.size = shared.Pt(24)
        title.font.color.rgb = shared.RGBColor.from_string(WORD_PRIMARY_COLOR)
        subtitle = document.add_paragraph().add_run(WORD_COVER_SUBTITLE)
        subtitle.font.size = shared.Pt(14)
        if not content.production:
            add_note(DEMO_MARK, WORD_WARNING_COLOR)
        # The cover date is taken at generation time and is not part of the model,
        # config_hash or JSON; the full hash stays the last metadata field.
        cover_rows = (("Tarih", _cover_date()), *content.cover_fields)
        add_table(("Alan", "Değer"), cover_rows)
        document.add_page_break()
        add_label("İçindekiler")
        add_field(
            document.add_paragraph(),
            r'TOC \o "1-3" \h \z \u',
            "İçindekiler tablosunu Word'de alanı güncelleyerek (F9) oluşturun.",
        )
        document.add_page_break()
        for section in content.word_sections:
            document.add_heading(section.title, level=1)
            for text in section.paragraphs:
                document.add_paragraph(text)
            # The release summary belongs to the last section (Yayin kimligi,
            # degisiklik notu); it is added once if the builder did not place it.
            if section.key == WORD_SECTION_TITLES[-1] and (
                content.change_note not in section.paragraphs
            ):
                document.add_paragraph(content.change_note)
            for table in section.tables:
                add_label(table.title)
                add_table(table.columns, table.rows)
            for example_id in section.example_ids:
                add_card(examples[example_id])
        document.save(where)
    except (OSError, ValueError, KeyError) as exc:
        raise EmitterError(where, f"DOCX cannot be written: {exc}") from exc


def emit_xlsx(content: IcdContent, path: Path) -> None:
    """Write the Excel ICD.

    Implements: MOD-GEN-021, XLS-R001, XLS-R002, XLS-R003, XLS-R004, XLS-R005

    Uses openpyxl via ``_load_office_module``. One sheet per EXCEL_SHEET_NAMES
    entry; Aptos or Calibri 10-11 pt; table header on row 5 or 6 with dark
    navy fill and white bold text; hex as text in Consolas 10 pt; 64-bit
    reset and mask as 16 hex digit text; formula-like literals stored as
    text; long frames as full text plus offset 16-byte rows; AutoFilter,
    freeze panes, column widths, print area, fit to one page wide, repeated
    print titles; internal hyperlinks only; no external workbook links.

    Args:
        content: ICD content.
        path: Target file path inside the staging directory.

    Raises:
        EmitterError: If the dependency is missing or writing fails.
    """
    openpyxl = _load_office_module("openpyxl", "xlsx")
    styles = _load_office_module("openpyxl.styles", "xlsx")
    utils = _load_office_module("openpyxl.utils", "xlsx")
    xl_errors = _load_office_module("openpyxl.utils.exceptions", "xlsx")
    xl_links = _load_office_module("openpyxl.worksheet.hyperlink", "xlsx")
    xl_props = _load_office_module("openpyxl.worksheet.properties", "xlsx")
    where = str(path)
    # Sheet names must be shorter than 31 characters and unique
    # (excel_icd_template_spec.md, Belge, bolum ve sheet duzeni).
    names = [sheet.key for sheet in content.excel_sheets]
    for name in names:
        if len(name) >= 31 or names.count(name) != 1:
            raise EmitterError(where, f"illegal or duplicate sheet name {name!r}")
    # Hex values and byte sequences are text in Consolas 10 pt; formula-like
    # literals stay text (excel_icd_template_spec.md, Tablolar ve veri gosterimi).
    hex_pattern = re.compile(r"^(?:0x[0-9A-Fa-f]+|[0-9A-F]{2}(?: [0-9A-F]{2})*)$")
    formula_prefixes = ("=", "+", "-", "@")
    # Long frames are given as full text plus offset rows of 16 bytes so that
    # every byte including the CRC stays readable (Uzun frame'lerin yerlesimi).
    bytes_per_chunk = 16
    # Column widths stay within 10..60 characters and longer text wraps; rows get
    # 15 pt per wrapped line so wrapped text is visible (Sayfa, tipografi).
    min_width = 10
    max_width = 60
    line_height = 15
    # SET requests produce no ACK; CMD follows HEADER and DIRECTION in the frame
    # (packet_and_command_spec.md).
    set_commands = (
        PROTOCOL_SPEC["commands"]["SET_RAM"],
        PROTOCOL_SPEC["commands"]["SET_REG"],
    )
    field_sizes = PROTOCOL_SPEC["field_sizes"]
    cmd_index = field_sizes["HEADER"] + field_sizes["DIRECTION"]
    examples = {example.example_id: example for example in content.examples}
    # ORNEKLER columns of the sheet layout table (Belge, bolum ve sheet duzeni).
    example_columns = (
        "Örnek ID",
        "İşlem",
        "Önkoşul",
        "İstek hex'i",
        "Yanıt hex'i veya ACK yok",
        "Decode sonucu veya ret sebebi",
        "Uyarı",
    )
    chunk_columns = ("Örnek ID", "Frame", "Offset", "Byte'lar")
    chunk_title = "Uzun frame parçaları (16 byte)"
    # Internal hyperlinks lead to the register and example rows (Belge, bolum ve
    # sheet duzeni); both names are EXCEL_SHEET_NAMES entries.
    register_sheet = "REGISTER"
    example_sheet = "ORNEKLER"
    layouts: dict[str, list[tuple[str, tuple[Any, ...]]]] = {}
    anchors: dict[tuple[str, str], tuple[str, int]] = {}
    for sheet in content.excel_sheets:
        # Rows 1..4 form the title band with title and profile information, so the
        # first table title is on row 5 and its header on row 6.
        rows: list[tuple[str, tuple[Any, ...]]] = [
            ("title", (sheet.title,)),
            ("band", (content.title,)),
            ("band", (content.change_note,)),
            ("band", ("" if content.production else DEMO_MARK,)),
        ]
        example_rows: list[tuple[str | int, ...]] = []
        split_frames: list[tuple[str, str, bytes]] = []
        for example_id in sheet.example_ids:
            example = examples[example_id]
            request = example.request
            is_set = (
                request is not None
                and not example.negative
                and len(request) > cmd_index
                and request[cmd_index] in set_commands
            )
            choices = "; ".join(
                f"{choice}: {value}" for choice, value in example.user_choices
            )
            if example.not_applicable is not None:
                # The record replaces the hex; no frame of the example is shown.
                request_text = NOT_APPLICABLE_TEXT
                response_text = NOT_APPLICABLE_TEXT
                result_text = _format_not_applicable(example.not_applicable)
            else:
                request_text = "Yok" if request is None else _format_hex_bytes(request)
                if example.response is not None:
                    response_text = _format_hex_bytes(example.response)
                elif is_set:
                    response_text = SET_RESPONSE_TEXT
                else:
                    response_text = "Yanıt yok"
                result_text = "\n".join(
                    part
                    for part in (
                        example.expected_effect,
                        *_example_crc_scopes(example),
                    )
                    if part
                )
                if request is not None:
                    split_frames.append((example_id, "Request", request))
                if example.response is not None:
                    split_frames.append((example_id, "Response", example.response))
            note = SET_NOTE_TEXT if is_set else ""
            warning_text = "\n".join(part for part in (note, example.warning) if part)
            example_rows.append(
                (
                    example_id,
                    example.operation,
                    "\n".join(
                        part
                        for part in (
                            example.preconditions,
                            f"Kullanıcı seçimleri: {choices}" if choices else "",
                        )
                        if part
                    ),
                    request_text,
                    response_text,
                    result_text,
                    warning_text,
                )
            )
        chunk_rows: list[tuple[str | int, ...]] = []
        for example_id, label, frame in split_frames:
            for start in range(0, len(frame), bytes_per_chunk):
                chunk = _format_hex_bytes(frame[start : start + bytes_per_chunk])
                chunk_rows.append((example_id, label, _hex_value(start, 16), chunk))
        tables = list(sheet.tables)
        if example_rows:
            tables.append(IcdTable("Örnekler", example_columns, tuple(example_rows)))
        if chunk_rows:
            tables.append(IcdTable(chunk_title, chunk_columns, tuple(chunk_rows)))
        for table in tables:
            rows.append(("label", (table.title,)))
            rows.append(("header", tuple(table.columns)))
            for values in table.rows:
                rows.append(("data", tuple(values)))
                key = str(values[0]) if values else ""
                if sheet.key == register_sheet and table is tables[0]:
                    anchors.setdefault(("REG", key), (sheet.key, len(rows)))
                if sheet.key == example_sheet and table.columns == example_columns:
                    anchors.setdefault(("EX", key), (sheet.key, len(rows)))
            rows.append(("blank", ()))
        for text in sheet.paragraphs:
            rows.append(("text", (text,)))
        if sheet.key == EXCEL_SHEET_NAMES[0]:
            # BASLANGIC carries the sheet links (Belge, bolum ve sheet duzeni).
            rows.append(("label", ("Sekme linkleri",)))
            rows.extend(("sheet_link", (name,)) for name in names)
        layouts[sheet.key] = rows
    normal_font = styles.Font(name="Calibri", size=11)
    bold_font = styles.Font(name="Calibri", size=11, bold=True)
    title_font = styles.Font(
        name="Calibri", size=14, bold=True, color=WORD_PRIMARY_COLOR
    )
    header_font = styles.Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    hex_font = styles.Font(name="Consolas", size=10)
    link_font = styles.Font(name="Calibri", size=11, color="0563C1", underline="single")
    # Dark navy header, light blue notes and light yellow warnings (Sayfa,
    # tipografi ve gorunum).
    header_fill, note_fill, warning_fill = (
        styles.PatternFill(fill_type="solid", start_color=color, end_color=color)
        for color in (WORD_PRIMARY_COLOR, WORD_SECONDARY_COLOR, WORD_WARNING_COLOR)
    )
    thin = styles.Side(style="thin", color="BFBFBF")
    border = styles.Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = styles.Alignment(wrap_text=True, vertical="top")

    def link(cell: Any, sheet_name: str, row: int) -> None:
        """Attach an internal hyperlink without any external relationship.

        Args:
            cell: Worksheet cell.
            sheet_name: Target sheet.
            row: Target row.
        """
        location = f"'{sheet_name}'!A{row}"
        cell.hyperlink = xl_links.Hyperlink(ref=cell.coordinate, location=location)
        cell.font = link_font

    def style_cell(cell: Any, kind: str, value: Any, sheet_name: str) -> None:
        """Apply the template style of a row kind to one cell.

        Args:
            cell: Worksheet cell.
            kind: Row kind of the layout.
            value: Written cell value.
            sheet_name: Sheet of the cell.
        """
        text = str(value)
        if kind == "title":
            cell.font = title_font
        elif kind == "band":
            cell.font = bold_font
            cell.fill = warning_fill if text == DEMO_MARK else note_fill
        elif kind == "label":
            cell.font = bold_font
        elif kind == "sheet_link":
            link(cell, text, 1)
        elif kind == "header":
            cell.font = header_font
            cell.fill = header_fill
            cell.border = border
            cell.alignment = wrap
        else:
            is_hex = isinstance(value, str) and hex_pattern.match(text) is not None
            cell.font = hex_font if is_hex else normal_font
            cell.alignment = wrap
        if kind != "data":
            return
        cell.border = border
        if NOT_APPLICABLE_TEXT in text:
            cell.fill = warning_fill
        anchor = anchors.get(("EX", text)) or anchors.get(("REG", text))
        if cell.column == 1 and anchor is not None and anchor[0] != sheet_name:
            link(cell, *anchor)

    try:
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        for sheet_name, rows in layouts.items():
            worksheet = workbook.create_sheet(title=sheet_name)
            table_rows = [values for kind, values in rows if kind in ("header", "data")]
            max_col = max((len(values) for values in table_rows), default=1)
            widths = dict.fromkeys(range(1, max_col + 1), min_width)
            for values in table_rows:
                for column, value in enumerate(values, start=1):
                    longest = max(len(part) for part in str(value).split("\n"))
                    widths[column] = max(widths[column], min(max_width, longest + 2))
            if any(kind == "text" for kind, _ in rows):
                widths[1] = max_width
            for column, width in widths.items():
                worksheet.column_dimensions[
                    utils.get_column_letter(column)
                ].width = width
            for row_number, (kind, values) in enumerate(rows, start=1):
                lines = 1
                for column, value in enumerate(values, start=1):
                    if value == "":
                        continue
                    cell = worksheet.cell(row=row_number, column=column, value=value)
                    if isinstance(value, str) and value.startswith(formula_prefixes):
                        cell.data_type = "s"
                    style_cell(cell, kind, value, sheet_name)
                    if kind in ("header", "data", "text"):
                        capacity = max(widths.get(column, min_width) - 2, 1)
                        needed = 0
                        for part in str(value).split("\n"):
                            needed += max(1, -(-len(part) // capacity))
                        lines = max(lines, needed)
                if lines > 1:
                    worksheet.row_dimensions[row_number].height = line_height * lines
            # AutoFilter on the real data range, freeze panes below the header and
            # after the id column, header row repeated on every printed page.
            header_rows = [
                number
                for number, (kind, _) in enumerate(rows, start=1)
                if kind == "header"
            ]
            if header_rows:
                first = header_rows[0]
                last = first
                while last < len(rows) and rows[last][0] == "data":
                    last += 1
                last_column = utils.get_column_letter(len(rows[first - 1][1]))
                worksheet.auto_filter.ref = f"A{first}:{last_column}{last}"
                worksheet.freeze_panes = f"B{first + 1}"
                worksheet.print_title_rows = f"{first}:{first}"
            # Print area covers only the used range, one page wide, automatic
            # height, landscape for wide tables (Cikti ve yayin kurallari).
            worksheet.print_area = f"A1:{utils.get_column_letter(max_col)}{len(rows)}"
            worksheet.page_setup.paperSize = worksheet.PAPERSIZE_A4
            worksheet.page_setup.orientation = (
                "landscape" if max_col > 3 else "portrait"
            )
            worksheet.page_setup.fitToWidth = 1
            worksheet.page_setup.fitToHeight = 0
            fit = xl_props.PageSetupProperties(fitToPage=True)
            worksheet.sheet_properties.pageSetUpPr = fit
        workbook.save(where)
    except (OSError, ValueError, KeyError, xl_errors.IllegalCharacterError) as exc:
        raise EmitterError(where, f"XLSX cannot be written: {exc}") from exc


def verify_outputs(
    model: NormalizedModel,
    examples: tuple[ExampleRecord, ...],
    stage_dir: Path,
    icd: str,
) -> None:
    """Reopen and check every staged output before publication.

    Implements: SUB-GEN-018, MOD-GEN-043

    Runs ``_check_vhdl_text`` for the four packages, ``_check_json_output``,
    ``_check_examples`` and, for each selected Office format only,
    ``_check_office_structure`` and the text checks on the reopened file.
    With ``icd == "none"`` no Office check runs.

    Args:
        model: Normalized model.
        examples: Example records.
        stage_dir: Staging directory with rtl/, host/ and icd/.
        icd: Selected ``--icd`` value.

    Raises:
        EmitterError: On any reopen, content, model equality or CRC failure.
    """
    rtl_dir = stage_dir / RTL_DIR_NAME
    # Required type and constant declarations per package, taken from the
    # emitter contracts; a missing one fails the VHDL text check (Yerel
    # kontroller, VHDL satiri). This is not a VHDL compilation.
    packages = (
        (
            COMM_ADDRESS_CONFIG_PKG_FILE,
            emit_comm_address_config_pkg(model),
            (
                "t_comm_addr",
                "t_addr_boundary",
                "C_ADDR_WIDTH",
                "C_TELEMETRY_REG_BASE",
                "C_REG_MAP_SIZE_BYTES",
                "C_TELEMETRY_REG_END_EXCLUSIVE",
                "C_MAX_TELEMETRY_PAYLOAD_BYTES",
                "C_MAX_SERVICE_SIZE_SET_RAM",
                "C_MAX_SERVICE_SIZE_GET_RAM",
                "C_MAX_SERVICE_SIZE_SET_REG",
                "C_MAX_SERVICE_SIZE_GET_REG",
                "C_PROTOCOL_VERSION_WORD",
                "C_CRC_POLY",
                "C_CRC_INIT",
            ),
        ),
        (
            MEM_LAYOUT_PKG_FILE,
            emit_mem_layout_pkg(model),
            (
                "t_region_id",
                "t_alias_id",
                "t_layout_addr",
                "C_REGION_BASE_COMM",
                "C_ALIAS_OFFSET_COMM",
                "C_ALIAS_LENGTH_COMM",
                "C_REGION_SIZE_BYTES",
                "C_TOTAL_RAM_SIZE_BYTES",
                "C_REGION_COUNT",
                "C_ALIAS_COUNT",
            ),
        ),
        (
            RAM_ADDRESS_MAP_PKG_FILE,
            emit_ram_address_map_pkg(model),
            (
                "t_ram_map_entry",
                "t_ram_map",
                "C_RAM_BLOCK_COUNT",
                "C_GET_RAM_LEGAL_BLOCK_COUNT",
                "C_RAM_MAP",
            ),
        ),
        (
            REG_ADDRESS_MAP_PKG_FILE,
            emit_reg_address_map_pkg(model),
            (
                "t_reg_id",
                "t_reg_map_entry",
                "t_reg_map",
                "C_REG_MAP",
                "C_REG_RESET_VALUE",
                "C_REG_RESERVED_MASK",
                "C_REG_WRITE_MASK",
                "C_TELEMETRY_DESCRIPTOR_COUNT",
                "C_DESC_BLOCK_BASE",
                "C_DESC_STRIDE_BYTES",
                "C_DIAG_SLOT_COUNT",
            ),
        ),
    )
    for file_name, expected_text, required_names in packages:
        _check_vhdl_text(rtl_dir / file_name, expected_text, required_names)
    # JSON and example checks run for every --icd value, including none
    # (Determinizm ve yayinlama, --icd secimi).
    _check_json_output(stage_dir / HOST_DIR_NAME / HOST_JSON_FILE, model)
    _check_examples(model, examples)
    icd_dir = stage_dir / ICD_DIR_NAME
    for output_format in _selected_office_formats(icd):
        if output_format == "docx":
            docx_path = icd_dir / DOCX_FILE
            _check_office_structure(
                _read_docx_sections(docx_path),
                WORD_SECTION_TITLES,
                model,
                examples,
                str(docx_path),
            )
        else:
            xlsx_path = icd_dir / XLSX_FILE
            _check_office_structure(
                _read_xlsx_sheets(xlsx_path),
                EXCEL_SHEET_NAMES,
                model,
                examples,
                str(xlsx_path),
            )


def publish_outputs(
    model: NormalizedModel,
    examples: tuple[ExampleRecord, ...],
    content: IcdContent,
    out_path: Path,
    icd: str,
) -> None:
    """Stage, verify and publish all selected outputs with a single rename.

    Implements: SUB-GEN-018, MOD-GEN-042, SUB-GEN-017

    Immediately before any write, an existing ``out_path`` (empty or not) is
    rejected. Outputs go to a STAGING_DIR_PREFIX sibling directory on the same
    filesystem, are checked by ``verify_outputs`` and the staging directory is
    renamed to ``out_path`` with one ``os.replace`` call; on failure
    ``shutil.rmtree`` removes the staging directory. On failure earlier
    publications are untouched and no single file is published.

    Args:
        model: Normalized model.
        examples: Example records.
        content: ICD content.
        out_path: Not yet existing publication directory.
        icd: Selected ``--icd`` value.

    Raises:
        EmitterError: If out_path exists, or on IO, dependency or check failure.
    """
    # The existence check is made immediately before the first write, the
    # staging directory included (Determinizm ve yayinlama, step 2).
    if out_path.exists() or out_path.is_symlink():
        raise EmitterError(
            str(out_path), "çıktı dizini zaten var; mevcut PATH üzerine yazılmaz"
        )
    parent = out_path.parent
    try:
        stage_dir = Path(tempfile.mkdtemp(prefix=STAGING_DIR_PREFIX, dir=parent))
    except OSError as exc:
        raise EmitterError(str(parent), f"geçici dizin oluşturulamadı: {exc}") from exc
    try:
        _write_staged_outputs(model, content, stage_dir, icd)
        verify_outputs(model, examples, stage_dir, icd)
        # On POSIX a rename replaces an empty target directory, so the target is
        # checked again right before the single publishing rename.
        if out_path.exists() or out_path.is_symlink():
            raise EmitterError(
                str(out_path), "çıktı dizini yayından önce oluştu; yayın yapılmadı"
            )
        os.replace(stage_dir, out_path)
    except OSError as exc:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise EmitterError(str(out_path), f"yayın IO hatası: {exc}") from exc
    except BaseException:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise


def format_summary(model: NormalizedModel, icd: str, check_only: bool) -> str:
    """Format the STDOUT run summary.

    Implements: SUB-GEN-024, SYS-GEN-003

    Lists profile name, config hash, region, alias, RAM block and register
    counts, total RAM bytes, selected outputs (none for ``--check``) and the
    production or DEMO state.

    Args:
        model: Normalized model.
        icd: Selected ``--icd`` value.
        check_only: True for ``--check``.

    Returns:
        Multi-line summary text.
    """
    if check_only:
        outputs_text = "none (--check, nothing is written)"
    else:
        outputs = [
            f"{RTL_DIR_NAME}/{COMM_ADDRESS_CONFIG_PKG_FILE}",
            f"{RTL_DIR_NAME}/{MEM_LAYOUT_PKG_FILE}",
            f"{RTL_DIR_NAME}/{RAM_ADDRESS_MAP_PKG_FILE}",
            f"{RTL_DIR_NAME}/{REG_ADDRESS_MAP_PKG_FILE}",
            f"{HOST_DIR_NAME}/{HOST_JSON_FILE}",
        ]
        office_files = {"docx": DOCX_FILE, "xlsx": XLSX_FILE}
        for output_format in _selected_office_formats(icd):
            outputs.append(f"{ICD_DIR_NAME}/{office_files[output_format]}")
        outputs_text = ", ".join(outputs)
    if model.demo:
        state = f"DEMO (production=false, {DEMO_MARK})"
    else:
        state = "production (production=true)"
    # Physical RAM capacity is an integration prerequisite and is not verified
    # by the generator (RAM yerlesimi; SYS-GEN-003).
    lines = (
        f"profile_name: {model.metadata.profile_name}",
        f"config_hash: {model.config_hash}",
        f"regions: {len(model.regions)}",
        f"aliases: {len(model.aliases)}",
        f"ram_blocks: {len(model.ram_blocks)}",
        f"registers: {len(model.cells)}",
        f"total_ram_bytes: {model.total_ram_size_bytes}",
        f"outputs: {outputs_text}",
        f"state: {state}",
        "physical_ram_capacity: integration prerequisite, not checked here",
    )
    return "\n".join(lines)


def format_error(error: GeneratorError) -> str:
    """Format an error line with exit code, config path and reason.

    Implements: SUB-GEN-025

    Args:
        error: Raised generator error.

    Returns:
        ``ERROR [exit <code>] <config_path>: <reason>``.
    """
    return f"ERROR [exit {error.exit_code}] {error.config_path}: {error.reason}"


def run(options: argparse.Namespace) -> int:
    """Execute one generator call.

    Implements: SUB-GEN-016, SUB-GEN-017, MOD-GEN-043

    Without ``--check`` a missing ``--out`` is an InputError (also with
    ``--demo``). Then select, parse and build the model; ``--check`` prints
    the summary and writes nothing even if ``--out`` is given. Otherwise builds
    examples and ICD content, publishes and prints the summary. A
    GeneratorError is printed to stderr with ``format_error``.

    Args:
        options: Namespace from ``parse_arguments``.

    Returns:
        EXIT_OK or the exit code of the raised GeneratorError.
    """
    try:
        # --out is mandatory for every call except --check, --demo included
        # (Amac, kapsam ve calisma sozlesmesi).
        if not options.check and options.out is None:
            raise InputError(
                "--out", "--check dışındaki her çağrıda (--demo dahil) --out zorunludur"
            )
        raw = select_config(options.demo)
        config = parse_config(raw, options.demo)
        model = build_model(config)
        if options.check:
            print(format_summary(model, options.icd, check_only=True))
            return EXIT_OK
        examples = build_examples(model)
        content = build_icd_content(model, examples)
        publish_outputs(model, examples, content, options.out, options.icd)
        print(format_summary(model, options.icd, check_only=False))
    except GeneratorError as error:
        print(format_error(error), file=sys.stderr)
        return error.exit_code
    return EXIT_OK


def _config_path(root: str, *parts: str | int) -> str:
    """Build a dotted config path for error messages.

    Implements: SUB-GEN-025

    Args:
        root: Root name (``USER_CONFIG`` or ``DEMO_CONFIG``) or a base path.
        *parts: Keys (``.key``) and indices (``[i]``) appended in order.

    Returns:
        Path such as ``USER_CONFIG.REGISTERS[0].fields[1].width``.
    """
    path = root
    for part in parts:
        # Indices are rendered as [i], keys as .key (SUB-GEN-025 error paths).
        if isinstance(part, int):
            path = f"{path}[{part}]"
        else:
            path = f"{path}.{part}"
    return path


def _require_mapping(
    value: Any, path: str, required: Sequence[str], optional: Sequence[str]
) -> Mapping[str, Any]:
    """Check that a value is a mapping with the allowed key set.

    Implements: MOD-GEN-033, SUB-GEN-025

    Args:
        value: Raw value.
        path: Config path of the value.
        required: Keys that must be present.
        optional: Keys that may be omitted.

    Returns:
        The mapping.

    Raises:
        InputError: If not a mapping, a required key is missing or a key is
            unknown.
    """
    if not isinstance(value, Mapping):
        raise InputError(path, f"expected a mapping, got {type(value).__name__}")
    # Keys without a canonical default are mandatory and are never filled; keys
    # outside the schema are rejected so that a typo cannot silently fall back to
    # a default (communication_artifact_generator.md, Amac, kapsam ve calisma
    # sozlesmesi: silent default values are forbidden).
    missing = [key for key in required if key not in value]
    if missing:
        raise InputError(_config_path(path, missing[0]), "mandatory key is missing")
    allowed = set(required) | set(optional)
    unknown = sorted(str(key) for key in value if key not in allowed)
    if unknown:
        raise InputError(_config_path(path, unknown[0]), "unknown key is not allowed")
    return value


def _require_sequence(value: Any, path: str) -> tuple[Any, ...]:
    """Check that a value is a tuple or list and return it as a tuple.

    Implements: MOD-GEN-033

    Args:
        value: Raw value.
        path: Config path of the value.

    Returns:
        The items as a tuple.

    Raises:
        InputError: If the value is not a tuple or list.
    """
    # Only tuples and lists are accepted as config sequences; strings and mappings
    # are rejected so that a single item is never iterated element by element.
    if not isinstance(value, (tuple, list)):
        raise InputError(path, f"expected a tuple or list, got {type(value).__name__}")
    return tuple(value)


def _require_int(
    value: Any, path: str, minimum: int | None = None, maximum: int | None = None
) -> int:
    """Check that a value is an integer (not bool, not float) within bounds.

    Implements: MOD-GEN-033

    Args:
        value: Raw value.
        path: Config path of the value.
        minimum: Inclusive lower bound or None.
        maximum: Inclusive upper bound or None.

    Returns:
        The integer.

    Raises:
        InputError: If the type or range is invalid.
    """
    # bool is a subclass of int and is rejected explicitly; fractional numbers are
    # never accepted (communication_artifact_generator.md, Statik dogrulama: kesirli
    # veya bool sayilar).
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError(path, f"expected an integer, got {type(value).__name__}")
    if minimum is not None and value < minimum:
        raise InputError(path, f"value {value} is below the minimum {minimum}")
    if maximum is not None and value > maximum:
        raise InputError(path, f"value {value} is above the maximum {maximum}")
    return value


def _require_str(value: Any, path: str, allow_empty: bool = False) -> str:
    """Check that a value is a string, optionally non-empty.

    Implements: MOD-GEN-033

    Args:
        value: Raw value.
        path: Config path of the value.
        allow_empty: True to accept an empty string.

    Returns:
        The string.

    Raises:
        InputError: If not a string or empty when not allowed.
    """
    if not isinstance(value, str):
        raise InputError(path, f"expected a string, got {type(value).__name__}")
    if not allow_empty and not value:
        raise InputError(path, "string must not be empty")
    return value


def _require_bool(value: Any, path: str) -> bool:
    """Check that a value is a bool.

    Implements: MOD-GEN-033

    Args:
        value: Raw value.
        path: Config path of the value.

    Returns:
        The bool.

    Raises:
        InputError: If the value is not a bool.
    """
    if not isinstance(value, bool):
        raise InputError(path, f"expected a bool, got {type(value).__name__}")
    return value


def _canonical_fields(value: Any, path: str, canonical_type: type) -> dict[str, Any]:
    """Check that a config item has its canonical type and list its fields.

    Implements: MOD-GEN-033, GEN-R001

    Args:
        value: Item of a USER CONFIG or DEMO section.
        path: Config path of the item.
        canonical_type: Expected canonical dataclass, for example RegDef.

    Returns:
        Field name to value mapping in declaration order (not recursive).

    Raises:
        InputError: If the item is not an instance of the canonical type.
    """
    # Sections are written with the canonical frozen dataclasses; any other item
    # type is an input error. Type hints do not validate, so the caller checks
    # every value one by one (communication_artifact_generator.md, Canonical
    # tipler).
    if not isinstance(value, canonical_type):
        raise InputError(
            path,
            f"expected {canonical_type.__name__}, got {type(value).__name__}",
        )
    return {
        field.name: getattr(value, field.name) for field in dataclasses.fields(value)
    }


def _validate_vhdl_identifier(name: str, path: str) -> None:
    """Check a name against VHDL basic identifier rules without conversion.

    Implements: MOD-GEN-033

    Must match VHDL_IDENTIFIER_PATTERN and must not be in VHDL_RESERVED_WORDS
    (case-insensitive).

    Args:
        name: Name to check.
        path: Config path of the name.

    Raises:
        InputError: If the name is not a legal identifier.
    """
    # Names are checked as given and never converted: VHDL basic identifier
    # syntax and no reserved word, compared case-insensitively
    # (adresleme_ve_namespace_mimarisi.md, RAM yapilandirmasi ve yerlesim).
    # fullmatch keeps a trailing newline from passing the anchored pattern.
    if not VHDL_IDENTIFIER_PATTERN.fullmatch(name):
        raise InputError(path, f"{name!r} is not a legal VHDL basic identifier")
    if name.lower() in VHDL_RESERVED_WORDS:
        raise InputError(path, f"{name!r} is a reserved VHDL word")


def _validate_ascii_code(value: Any, path: str) -> str:
    """Check a region or alias code; nothing is assigned or filled.

    Implements: SUB-GEN-032, MOD-GEN-033

    Args:
        value: Raw code value.
        path: Config path of the code.

    Returns:
        The single character code in 0x21..0x7E.

    Raises:
        InputError: If missing, not a one-character string or out of range.
    """
    # Codes are explicit inputs: a missing code is rejected and never assigned
    # from order or name (communication_artifact_generator.md, USER CONFIG ve
    # DEMO; adresleme_ve_namespace_mimarisi.md, RAM yapilandirmasi ve yerlesim).
    if value is None:
        raise InputError(path, "ASCII code is missing; codes are never assigned")
    if not isinstance(value, str) or len(value) != 1:
        raise InputError(
            path, f"ASCII code must be a one-character string, got {value!r}"
        )
    # Only single printable ASCII characters 0x21..0x7E are legal wire codes.
    code_point = ord(value)
    if not 0x21 <= code_point <= 0x7E:
        raise InputError(path, f"ASCII code 0x{code_point:02X} is outside 0x21..0x7E")
    return value


def _parse_metadata(raw: Any, path: str) -> Metadata:
    """Parse METADATA.

    Implements: SYS-INT-008, MOD-GEN-033

    ``protocol_version`` is a 3-item tuple or list of ints 0..255;
    ``map_revision`` and ``profile_name`` are strings (emptiness is checked by
    the production gate). All three keys are mandatory.

    Args:
        raw: Raw METADATA value.
        path: Config path of the section.

    Returns:
        Metadata.

    Raises:
        InputError: If a key is missing or has an invalid type or range.
    """
    section = _require_mapping(
        raw, path, ("protocol_version", "map_revision", "profile_name"), ()
    )
    version_path = _config_path(path, "protocol_version")
    parts = _require_sequence(section["protocol_version"], version_path)
    # protocol_version is MAJOR.MINOR.PATCH; every part fills one 8-bit field of
    # VERSION_WORD, hence the range 0..PROTOCOL_VERSION_PART_MAX
    # (communication_artifact_generator.md, SYSTEM_CONFIG servis tavanlari ve surum).
    if len(parts) != 3:
        raise InputError(version_path, "needs exactly 3 items")
    major, minor, patch = (
        _require_int(
            part, _config_path(version_path, index), 0, PROTOCOL_VERSION_PART_MAX
        )
        for index, part in enumerate(parts)
    )
    # Emptiness of the two texts is a production gate check (normal mode only),
    # so empty strings are accepted here (Statik dogrulama, Uretim kapisi).
    map_revision = _require_str(
        section["map_revision"], _config_path(path, "map_revision"), allow_empty=True
    )
    profile_name = _require_str(
        section["profile_name"], _config_path(path, "profile_name"), allow_empty=True
    )
    return Metadata(
        protocol_version=(major, minor, patch),
        map_revision=map_revision,
        profile_name=profile_name,
    )


def _parse_system_config(raw: Any, path: str) -> SystemConfig:
    """Parse SYSTEM_CONFIG and enforce the fixed profile.

    Implements: SYS-ADR-006, MOD-GEN-033

    Fixed keys must equal FIXED_SYSTEM_PROFILE and their sum
    ``telemetry_reg_base + reg_map_size_bytes`` must equal
    TELEMETRY_REG_END_EXCLUSIVE; ``max_telemetry_payload_bytes`` must be an
    int in 1..MAX_WIRE_LENGTH.

    Args:
        raw: Raw SYSTEM_CONFIG value.
        path: Config path of the section.

    Returns:
        SystemConfig.

    Raises:
        InputError: For a missing key, fixed profile deviation or range error.
    """
    max_payload_key = "max_telemetry_payload_bytes"
    section = _require_mapping(raw, path, (*FIXED_SYSTEM_PROFILE, max_payload_key), ())
    # Fixed V1 profile: addr_width, bytes per address, telemetry REG base and
    # REG window size are not editable; any deviation is a Sabit profil input
    # error (exit 2) and is not a source window collision.
    # Source: communication_artifact_generator.md, Statik dogrulama ve hata
    # davranisi (Sabit profil row); adresleme_ve_namespace_mimarisi.md, Sabit
    # telemetry penceresi.
    values: dict[str, int] = {}
    for key, expected in FIXED_SYSTEM_PROFILE.items():
        key_path = _config_path(path, key)
        value = _require_int(section[key], key_path)
        if value != expected:
            raise InputError(
                key_path,
                f"fixed V1 profile requires {expected} (0x{expected:X}), "
                f"got {value} (0x{value:X})",
            )
        values[key] = value
    # C_TELEMETRY_REG_END_EXCLUSIVE is the 17-bit boundary 0x10000; the static
    # condition telemetry_reg_base + reg_map_size_bytes = 0x10000 is checked
    # explicitly with unbounded integers, inequality is an error.
    # Source: communication_artifact_generator.md, Statik dogrulama ve hata
    # davranisi (C_TELEMETRY_REG_END_EXCLUSIVE row).
    end_exclusive = values["telemetry_reg_base"] + values["reg_map_size_bytes"]
    if end_exclusive != TELEMETRY_REG_END_EXCLUSIVE:
        raise InputError(
            path,
            "telemetry_reg_base + reg_map_size_bytes must equal "
            f"0x{TELEMETRY_REG_END_EXCLUSIVE:X}, got 0x{end_exclusive:X}",
        )
    # The telemetry payload ceiling is editable but bounded by the capacity of
    # the 16-bit wire LENGTH field: a positive int not above 65535 (exit 2).
    # Source: communication_artifact_generator.md, Statik dogrulama ve hata
    # davranisi (Servis ve payload araligi row).
    max_payload = _require_int(
        section[max_payload_key],
        _config_path(path, max_payload_key),
        minimum=1,
        maximum=MAX_WIRE_LENGTH,
    )
    return SystemConfig(
        addr_width=values["addr_width"],
        comm_bytes_per_addr=values["comm_bytes_per_addr"],
        algo_bytes_per_addr=values["algo_bytes_per_addr"],
        telemetry_reg_base=values["telemetry_reg_base"],
        reg_map_size_bytes=values["reg_map_size_bytes"],
        max_telemetry_payload_bytes=max_payload,
    )


def _parse_service_limits(raw: Any, path: str) -> ServiceLimits:
    """Parse SERVICE_LIMITS.

    Implements: SUB-GEN-051, MOD-GEN-033

    Each of the four keys is mandatory and an int in 1..MAX_WIRE_LENGTH; values
    below 64 are legal.

    Args:
        raw: Raw SERVICE_LIMITS value.
        path: Config path of the section.

    Returns:
        ServiceLimits.

    Raises:
        InputError: For a missing key or a value outside the range.
    """
    keys = (
        "max_set_ram_bytes",
        "max_get_ram_bytes",
        "max_set_reg_bytes",
        "max_get_reg_bytes",
    )
    section = _require_mapping(raw, path, keys, ())
    # Each ceiling is a positive int not above the 16-bit wire LENGTH capacity
    # (Statik dogrulama, Servis ve payload araligi). Values below 64 stay legal:
    # the 64-byte descriptor prerequisite is not a rejection rule (SYSTEM_CONFIG).
    values = {
        key: _require_int(section[key], _config_path(path, key), 1, MAX_WIRE_LENGTH)
        for key in keys
    }
    return ServiceLimits(
        max_set_ram_bytes=values["max_set_ram_bytes"],
        max_get_ram_bytes=values["max_get_ram_bytes"],
        max_set_reg_bytes=values["max_set_reg_bytes"],
        max_get_reg_bytes=values["max_get_reg_bytes"],
    )


def _parse_regions(raw: Any, path: str) -> tuple[RegionDef, ...]:
    """Parse REGIONS in declaration order.

    Implements: MOD-GEN-033, SUB-GEN-032

    Args:
        raw: Raw REGIONS value.
        path: Config path of the section.

    Returns:
        Region definitions.

    Raises:
        InputError: For an empty list, invalid name or code, or a code repeated
            among regions.
    """
    items = _require_sequence(raw, path)
    if not items:
        raise InputError(path, "region list must not be empty")
    # Region codes are explicit inputs, unique among regions; nothing is assigned
    # by order or name (adresleme_ve_namespace_mimarisi.md, RAM yapilandirmasi ve
    # yerlesim). Case-insensitive name uniqueness is checked by
    # _validate_symbol_uniqueness.
    seen_codes: dict[str, int] = {}
    regions: list[RegionDef] = []
    for index, item in enumerate(items):
        item_path = _config_path(path, index)
        entry = _canonical_fields(item, item_path, RegionDef)
        name_path = _config_path(item_path, "name")
        name = _require_str(entry["name"], name_path)
        _validate_vhdl_identifier(name, name_path)
        code_path = _config_path(item_path, "code")
        code = _validate_ascii_code(entry["code"], code_path)
        first_index = seen_codes.get(code)
        if first_index is not None:
            raise InputError(
                code_path, f"duplicate code {code!r} (index {first_index})"
            )
        seen_codes[code] = index
        regions.append(RegionDef(name=name, code=code))
    return tuple(regions)


def _parse_aliases(raw: Any, path: str) -> tuple[AliasDef, ...]:
    """Parse ALIASES in declaration order.

    Implements: MOD-GEN-033, SUB-GEN-032, SYS-INT-007

    Args:
        raw: Raw ALIASES value.
        path: Config path of the section.

    Returns:
        Alias definitions.

    Raises:
        InputError: For an empty list, invalid name or code, a code repeated
            among aliases, or a word_count that is not a positive int.
    """
    items = _require_sequence(raw, path)
    if not items:
        raise InputError(path, "alias list must not be empty")
    # Alias codes are explicit inputs, unique among aliases only (they may reuse a
    # region code); word_count is a positive int and the placement derived from it
    # does not depend on the codes (adresleme_ve_namespace_mimarisi.md, RAM
    # yapilandirmasi ve yerlesim; communication.md, Urun entegrasyon girdileri).
    seen_codes: dict[str, int] = {}
    aliases: list[AliasDef] = []
    for index, item in enumerate(items):
        item_path = _config_path(path, index)
        entry = _canonical_fields(item, item_path, AliasDef)
        name_path = _config_path(item_path, "name")
        name = _require_str(entry["name"], name_path)
        _validate_vhdl_identifier(name, name_path)
        code_path = _config_path(item_path, "code")
        code = _validate_ascii_code(entry["code"], code_path)
        first_index = seen_codes.get(code)
        if first_index is not None:
            raise InputError(
                code_path, f"duplicate code {code!r} (index {first_index})"
            )
        seen_codes[code] = index
        count_path = _config_path(item_path, "word_count")
        word_count = _require_int(entry["word_count"], count_path, minimum=1)
        aliases.append(AliasDef(name=name, code=code, word_count=word_count))
    return tuple(aliases)


def _parse_field(raw: Any, path: str) -> FieldDef:
    """Parse one FieldDef.

    Implements: SUB-GEN-067, SUB-GEN-068, MOD-GEN-033

    ``name``, ``lsb`` (>= 0) and ``width`` (> 0) are mandatory; enum values
    must be unique ints in ``0..2**width-1`` with unique labels; a reserved
    field must not carry enum values.

    Args:
        raw: Raw field mapping.
        path: Config path of the field.

    Returns:
        FieldDef with enum pairs as a tuple.

    Raises:
        InputError: For type, range or enum errors.
    """
    section = _canonical_fields(raw, path, FieldDef)
    name_path = _config_path(path, "name")
    name = _require_str(section["name"], name_path)
    _validate_vhdl_identifier(name, name_path)
    lsb = _require_int(section["lsb"], _config_path(path, "lsb"), minimum=0)
    width = _require_int(section["width"], _config_path(path, "width"), minimum=1)
    description = _require_str(
        section.get("description", ""),
        _config_path(path, "description"),
        allow_empty=True,
    )
    reserved = _require_bool(
        section.get("reserved", False), _config_path(path, "reserved")
    )
    enum_closed = _require_bool(
        section.get("enum_closed", False), _config_path(path, "enum_closed")
    )
    enum_path = _config_path(path, "enum_values")
    raw_enum = _require_sequence(section.get("enum_values", ()), enum_path)
    # A reserved field carries no enum (Field modeli, reserved field).
    if reserved and (raw_enum or enum_closed):
        raise InputError(enum_path, "a reserved field must not carry enum values")
    # Enum values must be unique and fit 0..2^width-1; labels are unique inside
    # the field (Field modeli, enum_values).
    max_value = (1 << width) - 1
    pairs: list[tuple[int, str]] = []
    seen_values: set[int] = set()
    seen_labels: set[str] = set()
    for index, item in enumerate(raw_enum):
        item_path = _config_path(enum_path, index)
        pair = _require_sequence(item, item_path)
        if len(pair) != 2:
            raise InputError(item_path, "an enum entry must be a (value, label) pair")
        value = _require_int(pair[0], _config_path(item_path, 0), 0, max_value)
        label_path = _config_path(item_path, 1)
        label = _require_str(pair[1], label_path)
        # The label becomes part of a generated VHDL constant name, so it must be
        # a legal basic identifier and unique without case distinction
        # (communication_artifact_generator.md, Isimler ve kodlar).
        _validate_vhdl_identifier(label, label_path)
        if value in seen_values:
            raise InputError(item_path, f"duplicate enum value {value}")
        if label.upper() in seen_labels:
            raise InputError(item_path, f"duplicate enum label {label}")
        seen_values.add(value)
        seen_labels.add(label.upper())
        pairs.append((value, label))
    return FieldDef(
        name=name,
        lsb=lsb,
        width=width,
        description=description,
        enum_values=tuple(pairs),
        enum_closed=enum_closed,
        reserved=reserved,
    )


def _parse_register(raw: Any, path: str) -> RegDef:
    """Parse one direct RegDef.

    Implements: MOD-GEN-033

    ``name``, ``address`` (>= 0), ``size_bytes`` (> 0) and ``access`` are
    mandatory; ``reset`` is a non-negative int or PROTOCOL_VERSION_RESET;
    attributes are checked by ``_validate_cell_attributes``.

    Args:
        raw: Raw register mapping.
        path: Config path of the register.

    Returns:
        RegDef.

    Raises:
        InputError: For type, value or combination errors.
    """
    # Items are canonical RegDef instances; every field is present and an
    # omitted constructor argument carries the canonical default.
    entry = _canonical_fields(raw, path, RegDef)
    name_path = _config_path(path, "name")
    name = _require_str(entry["name"], name_path)
    _validate_vhdl_identifier(name, name_path)
    address = _require_int(entry["address"], _config_path(path, "address"), minimum=0)
    size_bytes = _require_int(
        entry["size_bytes"], _config_path(path, "size_bytes"), minimum=1
    )
    access = _require_str(entry["access"], _config_path(path, "access"))
    optional_values: dict[str, Any] = {}
    if "description" in entry:
        optional_values["description"] = _require_str(
            entry["description"], _config_path(path, "description"), allow_empty=True
        )
    if "reset" in entry:
        # A reset is a non-negative integer or the PROTOCOL_VERSION special text;
        # role consistency and width overflow are checked later in the model build
        # (communication_artifact_generator.md, Statik dogrulama ve hata davranisi).
        reset_path = _config_path(path, "reset")
        reset_raw = entry["reset"]
        if isinstance(reset_raw, str):
            if reset_raw != PROTOCOL_VERSION_RESET:
                raise InputError(
                    reset_path, f"text reset must be {PROTOCOL_VERSION_RESET!r}"
                )
            optional_values["reset"] = reset_raw
        else:
            optional_values["reset"] = _require_int(reset_raw, reset_path, minimum=0)
    for key in (
        "role",
        "read_shape",
        "write_shape",
        "read_effect",
        "write_effect",
        "commit_domain",
    ):
        if key in entry:
            optional_values[key] = _require_str(entry[key], _config_path(path, key))
    if "fields" in entry:
        fields_path = _config_path(path, "fields")
        field_items = _require_sequence(entry["fields"], fields_path)
        optional_values["fields"] = tuple(
            _parse_field(item, _config_path(fields_path, index))
            for index, item in enumerate(field_items)
        )
    reg = RegDef(
        name=name,
        address=address,
        size_bytes=size_bytes,
        access=access,
        **optional_values,
    )
    # Values and combinations are checked on the effective attributes, including
    # the canonical defaults of omitted keys.
    _validate_cell_attributes(
        reg.access,
        reg.read_shape,
        reg.write_shape,
        reg.read_effect,
        reg.write_effect,
        reg.commit_domain,
        reg.role,
        path,
    )
    return reg


def _parse_register_group(raw: Any, path: str) -> RegGroupDef:
    """Parse one RegGroupDef and its naming branch.

    Implements: MOD-GEN-033, SUB-GEN-060

    ``count`` with empty ``member_names`` requires ``count > 0`` and is not
    allowed for role DIAG_COUNTER; ``member_names`` requires ``count=None``;
    ``count=None`` with empty ``member_names``, a count with non-empty
    member_names and ``count <= 0`` are rejected; member_descriptions, when
    given, match the member count; stride_bytes and size_bytes are positive.

    Args:
        raw: Raw group mapping.
        path: Config path of the group.

    Returns:
        RegGroupDef.

    Raises:
        InputError: For branch, type, value or combination errors.
    """
    group = _canonical_fields(raw, path, RegGroupDef)
    name_path = _config_path(path, "name")
    name = _require_str(group["name"], name_path)
    _validate_vhdl_identifier(name, name_path)
    base_address = _require_int(
        group["base_address"],
        _config_path(path, "base_address"),
        minimum=0,
    )
    # size<=0 is a Girdi rejection (exit 2); stride < size is an overlap that the
    # derived layout check rejects with exit 3 (Group expansion, Uye adresi).
    stride_bytes = _require_int(
        group["stride_bytes"],
        _config_path(path, "stride_bytes"),
        minimum=1,
    )
    size_bytes = _require_int(
        group["size_bytes"],
        _config_path(path, "size_bytes"),
        minimum=1,
    )
    access = _require_str(group["access"], _config_path(path, "access"))
    role = _require_str(group.get("role", "ORDINARY"), _config_path(path, "role"))
    count_path = _config_path(path, "count")
    count_raw = group.get("count")
    count = None if count_raw is None else _require_int(count_raw, count_path)
    names_path = _config_path(path, "member_names")
    raw_names = _require_sequence(group.get("member_names", ()), names_path)
    names: list[str] = []
    for index, item in enumerate(raw_names):
        item_path = _config_path(names_path, index)
        member_name = _require_str(item, item_path)
        _validate_vhdl_identifier(member_name, item_path)
        names.append(member_name)
    member_names = tuple(names)
    # Naming branch rules of Group expansion (communication_artifact_generator.md):
    # exactly one of count and member_names is given, count is positive and the
    # DIAG_COUNTER group only uses the member_names branch; all are exit 2.
    if count is None and not member_names:
        raise InputError(path, "neither count nor member_names is given")
    if count is not None and member_names:
        raise InputError(path, "count and non-empty member_names given together")
    if count is not None and count <= 0:
        raise InputError(count_path, f"count must be positive, got {count}")
    if count is not None and role == "DIAG_COUNTER":
        raise InputError(
            count_path,
            "role DIAG_COUNTER group must use member_names, not count",
        )
    member_count = len(member_names) if count is None else count
    desc_path = _config_path(path, "member_descriptions")
    raw_descs = _require_sequence(group.get("member_descriptions", ()), desc_path)
    member_descriptions = tuple(
        _require_str(item, _config_path(desc_path, index), allow_empty=True)
        for index, item in enumerate(raw_descs)
    )
    # Per-member descriptions, when given, must match the member count
    # (Group expansion, member_descriptions row).
    if member_descriptions and len(member_descriptions) != member_count:
        raise InputError(
            desc_path,
            f"{len(member_descriptions)} descriptions for {member_count} members",
        )
    description = _require_str(
        group.get("description", ""),
        _config_path(path, "description"),
        allow_empty=True,
    )
    reset_path = _config_path(path, "reset")
    reset_raw = group.get("reset", 0)
    reset: int | str
    if isinstance(reset_raw, str):
        if reset_raw != PROTOCOL_VERSION_RESET:
            raise InputError(
                reset_path,
                f"reset text must be {PROTOCOL_VERSION_RESET!r}, got {reset_raw!r}",
            )
        reset = reset_raw
    else:
        reset = _require_int(reset_raw, reset_path, minimum=0)
    read_shape = _require_str(
        group.get("read_shape", "FULL_CELL_ONLY"),
        _config_path(path, "read_shape"),
    )
    write_shape = _require_str(
        group.get("write_shape", "FULL_CELL_ONLY"),
        _config_path(path, "write_shape"),
    )
    read_effect = _require_str(
        group.get("read_effect", "NORMAL"),
        _config_path(path, "read_effect"),
    )
    write_effect = _require_str(
        group.get("write_effect", "NORMAL"),
        _config_path(path, "write_effect"),
    )
    commit_domain = _require_str(
        group.get("commit_domain", "NONE"),
        _config_path(path, "commit_domain"),
    )
    _validate_cell_attributes(
        access,
        read_shape,
        write_shape,
        read_effect,
        write_effect,
        commit_domain,
        role,
        path,
    )
    # The FieldDef tuple is kept unchanged so that every expanded member carries
    # the same fields (Group expansion, RegGroupDef.fields rows).
    fields_path = _config_path(path, "fields")
    raw_fields = _require_sequence(group.get("fields", ()), fields_path)
    fields = tuple(
        _parse_field(item, _config_path(fields_path, index))
        for index, item in enumerate(raw_fields)
    )
    return RegGroupDef(
        name=name,
        base_address=base_address,
        stride_bytes=stride_bytes,
        size_bytes=size_bytes,
        access=access,
        count=count,
        member_names=member_names,
        member_descriptions=member_descriptions,
        description=description,
        reset=reset,
        role=role,
        read_shape=read_shape,
        write_shape=write_shape,
        read_effect=read_effect,
        write_effect=write_effect,
        commit_domain=commit_domain,
        fields=fields,
    )


def _parse_diagnostic_bindings(
    raw: Any, path: str, groups: tuple[RegGroupDef, ...]
) -> tuple[DiagnosticBindingDef, ...]:
    """Parse and validate DIAGNOSTIC_BINDINGS.

    Implements: MOD-GEN-033, MOD-TXP-005

    Membership is checked against member_names of the DIAG_COUNTER group only
    when exactly one such group exists; with zero or several groups the
    membership checks are skipped so that ``_validate_group_roles`` rejects
    the config with exit 3. Type checks of each binding always run. Rejects
    unknown or repeated member_name, a missing
    binding for a member other than RESERVED_DIAG_MEMBER, None event or
    status_bit, or a status_bit that is not an int in 0..STATUS_BIT_MAX for
    other members, and a set event or status_bit for RESERVED_DIAG_MEMBER.
    A missing RESERVED_DIAG_MEMBER binding is accepted.

    Args:
        raw: Raw DIAGNOSTIC_BINDINGS value.
        path: Config path of the section.
        groups: Parsed register groups.

    Returns:
        Binding definitions.

    Raises:
        InputError: For any binding rejection.
    """
    entries = _require_sequence(raw, path)
    diag_groups = [group for group in groups if group.role == "DIAG_COUNTER"]
    bindings: list[DiagnosticBindingDef] = []
    seen: dict[str, str] = {}
    for index, item in enumerate(entries):
        item_path = _config_path(path, index)
        entry = _canonical_fields(item, item_path, DiagnosticBindingDef)
        name_path = _config_path(item_path, "member_name")
        member_name = _require_str(entry["member_name"], name_path)
        if member_name in seen:
            raise InputError(
                name_path,
                f"duplicate binding for {member_name!r}; see {seen[member_name]}",
            )
        event_path = _config_path(item_path, "event")
        event_raw = entry.get("event")
        event = None if event_raw is None else _require_str(event_raw, event_path)
        # status_bit selects the ERROR_STATUS bit that REG_ADDRESS_MAP_PKG binds to
        # the event (e.g. TX errors on bit 6, tx_parser.md Hatalar ve iptal); it
        # must be an int in 0..7 (generator spec, Girdi: DIAGNOSTIC_BINDINGS).
        bit_raw = entry.get("status_bit")
        status_bit: int | None = None
        if bit_raw is not None:
            bit_path = _config_path(item_path, "status_bit")
            status_bit = _require_int(bit_raw, bit_path, 0, STATUS_BIT_MAX)
        source_description = _require_str(
            entry.get("source_description", ""),
            _config_path(item_path, "source_description"),
            allow_empty=True,
        )
        # The reserved slot has no event; every other member needs both values.
        if member_name == RESERVED_DIAG_MEMBER:
            if event is not None or status_bit is not None:
                raise InputError(
                    item_path,
                    f"{RESERVED_DIAG_MEMBER} binding must not set event/status_bit",
                )
        elif event is None or status_bit is None:
            raise InputError(
                item_path,
                f"binding of {member_name!r} needs event and status_bit",
            )
        seen[member_name] = item_path
        binding = DiagnosticBindingDef(
            member_name=member_name,
            event=event,
            status_bit=status_bit,
            source_description=source_description,
        )
        bindings.append(binding)
    # Membership only exists against a single DIAG_COUNTER group; zero or several
    # groups are left to _validate_group_roles (Turetilmis model, exit 3).
    if len(diag_groups) == 1:
        group = diag_groups[0]
        for member_name, binding_path in seen.items():
            if member_name not in group.member_names:
                raise InputError(
                    _config_path(binding_path, "member_name"),
                    f"{member_name!r} is not a member of group {group.name!r}",
                )
        # A missing RESERVED_RAM_ACCESS binding equals a binding with None event
        # and status_bit and is accepted (Statik dogrulama ve hata davranisi).
        for member_name in group.member_names:
            if member_name != RESERVED_DIAG_MEMBER and member_name not in seen:
                raise InputError(
                    path,
                    f"no binding for diagnostic member {member_name!r}",
                )
    return tuple(bindings)


def _validate_cell_attributes(
    access: str,
    read_shape: str,
    write_shape: str,
    read_effect: str,
    write_effect: str,
    commit_domain: str,
    role: str,
    path: str,
) -> None:
    """Check allowed values and combinations of cell attributes.

    Implements: MOD-GEN-033

    Values must be in ACCESS_VALUES, SHAPE_VALUES, READ_EFFECT_VALUES,
    WRITE_EFFECT_VALUES, COMMIT_DOMAIN_VALUES and ROLE_VALUES. Rejected: WO
    with CLEAR, RO with COMMAND or W1C, a side-effect (CLEAR, COMMAND, W1C)
    with a domain other than NONE, and a role whose ROLE_REQUIRED_DOMAIN
    differs from commit_domain.

    Args:
        access: Access value.
        read_shape: Read shape.
        write_shape: Write shape.
        read_effect: Read effect.
        write_effect: Write effect.
        commit_domain: Commit domain.
        role: Role.
        path: Config path of the cell or group.

    Raises:
        InputError: For an unsupported value or forbidden combination.
    """
    allowed_values = (
        ("access", access, ACCESS_VALUES),
        ("read_shape", read_shape, SHAPE_VALUES),
        ("write_shape", write_shape, SHAPE_VALUES),
        ("read_effect", read_effect, READ_EFFECT_VALUES),
        ("write_effect", write_effect, WRITE_EFFECT_VALUES),
        ("commit_domain", commit_domain, COMMIT_DOMAIN_VALUES),
        ("role", role, ROLE_VALUES),
    )
    for key, value, allowed in allowed_values:
        if value not in allowed:
            raise InputError(
                _config_path(path, key),
                f"unsupported value {value!r}; allowed: {', '.join(allowed)}",
            )
    # A write-only cell has no read side effect and a read-only cell has no write
    # side effect (generator spec, izinli degerler ve kombinasyonlar).
    if access == "WO" and read_effect == "CLEAR":
        raise InputError(
            _config_path(path, "read_effect"),
            "CLEAR read effect on a WO cell",
        )
    if access == "RO" and write_effect in ("COMMAND", "W1C"):
        raise InputError(
            _config_path(path, "write_effect"),
            f"{write_effect} write effect on a RO cell",
        )
    # Side-effect cells are outside every commit domain.
    side_effect = read_effect == "CLEAR" or write_effect in ("COMMAND", "W1C")
    if side_effect and commit_domain != "NONE":
        raise InputError(
            _config_path(path, "commit_domain"),
            f"a side-effect cell must use commit domain NONE, got {commit_domain}",
        )
    # MODE and DESCRIPTOR role cells are bound to their own commit domain.
    required_domain = ROLE_REQUIRED_DOMAIN.get(role)
    if required_domain is not None and commit_domain != required_domain:
        raise InputError(
            _config_path(path, "commit_domain"),
            f"role {role} needs commit domain {required_domain}, got {commit_domain}",
        )


def _validate_symbol_uniqueness(config: ConfigInput) -> None:
    """Check case-insensitive uniqueness of VHDL symbols.

    Implements: MOD-GEN-033

    Region names, alias names, direct register names, group names and expanded
    member names must be unique within their kind and registers versus
    members; field names must be unique within a cell.

    Args:
        config: Parsed config.

    Raises:
        InputError: For a duplicate name.
    """
    root = config.root
    region_names: list[tuple[str, str]] = []
    for index, region in enumerate(config.regions):
        region_names.append((region.name, _config_path(root, "REGIONS", index)))
    alias_names: list[tuple[str, str]] = []
    for index, alias in enumerate(config.aliases):
        alias_names.append((alias.name, _config_path(root, "ALIASES", index)))
    # Direct registers and expanded group members share one VHDL symbol space
    # (t_reg_id); count branch names are <group>_<i> (Group expansion).
    cell_names: list[tuple[str, str]] = []
    group_names: list[tuple[str, str]] = []
    field_spaces: list[tuple[str, list[tuple[str, str]]]] = []
    for index, reg in enumerate(config.registers):
        reg_path = _config_path(root, "REGISTERS", index)
        cell_names.append((reg.name, reg_path))
        reg_fields: list[tuple[str, str]] = []
        for field_index, field in enumerate(reg.fields):
            field_path = _config_path(reg_path, "fields", field_index)
            reg_fields.append((field.name, field_path))
        field_spaces.append((f"field of {reg.name}", reg_fields))
    for index, group in enumerate(config.register_groups):
        group_path = _config_path(root, "REGISTER_GROUPS", index)
        group_names.append((group.name, group_path))
        if group.count is not None:
            for member in range(group.count):
                cell_names.append((f"{group.name}_{member}", group_path))
        else:
            for member, member_name in enumerate(group.member_names):
                member_path = _config_path(group_path, "member_names", member)
                cell_names.append((member_name, member_path))
        # Every member carries the group fields unchanged, so they are checked once.
        group_fields: list[tuple[str, str]] = []
        for field_index, field in enumerate(group.fields):
            field_path = _config_path(group_path, "fields", field_index)
            group_fields.append((field.name, field_path))
        field_spaces.append((f"field of group {group.name}", group_fields))
    namespaces = [
        ("region", region_names),
        ("alias", alias_names),
        ("register group", group_names),
        ("register", cell_names),
        *field_spaces,
    ]
    # VHDL identifiers are case-insensitive, so names are compared upper-cased
    # and are never converted (adresleme_ve_namespace_mimarisi.md, VHDL sembolleri).
    for kind, entries in namespaces:
        seen: dict[str, str] = {}
        for name, name_path in entries:
            key = name.upper()
            if key in seen:
                raise InputError(
                    name_path,
                    f"duplicate {kind} name {name!r}; see {seen[key]}",
                )
            seen[key] = name_path


def _validate_production_gate(config: ConfigInput) -> None:
    """Apply the normal mode production gate; no-op in DEMO mode.

    Implements: SUB-GEN-032, SYS-INT-008

    Rejects protocol_version ``(0, 0, 0)``, empty map_revision or profile_name
    and missing mandatory descriptions (registers, groups without a common or
    complete per-member description, non-reserved fields, bindings other than
    RESERVED_DIAG_MEMBER).

    Args:
        config: Parsed config.

    Raises:
        InputError: For any production gate violation.
    """
    # The production gate applies only in normal mode; DEMO is exempt from the
    # production metadata, ASCII and description conditions
    # (communication_artifact_generator.md, Statik dogrulama ve hata davranisi).
    if config.demo:
        return
    root = config.root
    metadata = config.metadata
    # 0.0.0 is the DEMO protocol sentinel and is not a product version; the
    # version word is derived from this explicit METADATA input (SYS-INT-008).
    if metadata.protocol_version == (0, 0, 0):
        raise InputError(
            _config_path(root, "METADATA", "protocol_version"),
            "protocol_version 0.0.0 is not allowed in normal mode",
        )
    if not metadata.map_revision.strip():
        raise InputError(
            _config_path(root, "METADATA", "map_revision"),
            "map_revision must not be empty in normal mode",
        )
    if not metadata.profile_name.strip():
        raise InputError(
            _config_path(root, "METADATA", "profile_name"),
            "profile_name must not be empty in normal mode",
        )
    for reg_index, reg in enumerate(config.registers):
        if not reg.description.strip():
            raise InputError(
                _config_path(root, "REGISTERS", reg_index, "description"),
                "register description is mandatory in normal mode",
            )
        for field_index, field in enumerate(reg.fields):
            if not field.reserved and not field.description.strip():
                raise InputError(
                    _config_path(
                        root,
                        "REGISTERS",
                        reg_index,
                        "fields",
                        field_index,
                        "description",
                    ),
                    "field description is mandatory in normal mode",
                )
    for group_index, group in enumerate(config.register_groups):
        # A group is described either by its common description or by a
        # complete, non-empty description for every expanded member.
        if group.count is not None:
            member_count = group.count
        else:
            member_count = len(group.member_names)
        per_member_complete = len(group.member_descriptions) == member_count and all(
            text.strip() for text in group.member_descriptions
        )
        if not group.description.strip() and not per_member_complete:
            raise InputError(
                _config_path(root, "REGISTER_GROUPS", group_index, "description"),
                "group needs a common or complete per-member description",
            )
        for field_index, field in enumerate(group.fields):
            if not field.reserved and not field.description.strip():
                raise InputError(
                    _config_path(
                        root,
                        "REGISTER_GROUPS",
                        group_index,
                        "fields",
                        field_index,
                        "description",
                    ),
                    "field description is mandatory in normal mode",
                )
    for binding_index, binding in enumerate(config.diagnostic_bindings):
        # The reserved slot has no bound event, so it has no source to describe.
        if binding.member_name == RESERVED_DIAG_MEMBER:
            continue
        if not binding.source_description.strip():
            raise InputError(
                _config_path(
                    root, "DIAGNOSTIC_BINDINGS", binding_index, "source_description"
                ),
                "binding source_description is mandatory in normal mode",
            )


def _validate_reset_consistency(cells: tuple[ExpandedCell, ...]) -> None:
    """Check the reset-protocol consistency of role cells in every mode.

    Implements: SUB-GEN-070

    A MODE or DESCRIPTOR cell with a numeric reset that fits the width but is
    not 0, or with the PROTOCOL_VERSION text, and a PROTOCOL_VERSION role cell
    with a numeric reset that fits the width are rejected. Resets that do not
    fit are left to the overflow check (exit 3).

    Args:
        cells: Expanded cells.

    Raises:
        InputError: For a reset-protocol inconsistency.
    """
    # Reset-protocol consistency holds in normal and DEMO mode alike: MODE and
    # DESCRIPTOR cells reset to numeric 0, the PROTOCOL_VERSION role cell resets
    # only to the PROTOCOL_VERSION text. A numeric reset that does not fit the
    # cell is left to the reset overflow check (exit 3)
    # (communication_artifact_generator.md, Statik dogrulama ve hata davranisi).
    for cell in cells:
        reg = cell.reg
        reset_path = _config_path(cell.config_path, "reset")
        width_limit = 1 << (8 * reg.size_bytes)
        if reg.role in ZERO_RESET_ROLES:
            if isinstance(reg.reset, str):
                raise InputError(
                    reset_path,
                    f"role {reg.role} requires numeric reset 0, got {reg.reset!r}",
                )
            if reg.reset != 0 and reg.reset < width_limit:
                raise InputError(
                    reset_path,
                    f"role {reg.role} requires numeric reset 0, got {reg.reset}",
                )
        elif reg.role == PROTOCOL_VERSION_RESET:
            if not isinstance(reg.reset, str) and reg.reset < width_limit:
                raise InputError(
                    reset_path,
                    "role PROTOCOL_VERSION accepts only the PROTOCOL_VERSION reset "
                    f"text, got numeric {reg.reset}",
                )
        elif isinstance(reg.reset, str):
            # Cells whose role is not PROTOCOL_VERSION have a numeric reset only;
            # the special text must not be silently turned into VERSION_WORD.
            raise InputError(
                reset_path,
                f"role {reg.role} requires a numeric reset, got text {reg.reset!r}",
            )


def _validate_role_widths(cells: tuple[ExpandedCell, ...]) -> None:
    """Check the fixed 4-byte width of MODE and PROTOCOL_VERSION role cells.

    Implements: SUB-GEN-070

    Applies to direct cells and expanded members of FIXED_WIDTH_ROLES
    independent of names.

    Args:
        cells: Expanded cells.

    Raises:
        ModelError: If such a cell has ``size_bytes != FIXED_ROLE_SIZE_BYTES``.
    """
    # MODE and PROTOCOL_VERSION role cells are 4 bytes wide in every supported
    # profile, for direct cells and expanded group members regardless of names;
    # a deviation is a derived model error (exit 3)
    # (communication_artifact_generator.md, Statik dogrulama ve hata davranisi).
    for cell in cells:
        reg = cell.reg
        if reg.role in FIXED_WIDTH_ROLES and reg.size_bytes != FIXED_ROLE_SIZE_BYTES:
            raise ModelError(
                _config_path(cell.config_path, "size_bytes"),
                f"role {reg.role} requires size_bytes {FIXED_ROLE_SIZE_BYTES}, "
                f"got {reg.size_bytes}",
            )


def _validate_group_roles(config: ConfigInput, cells: tuple[ExpandedCell, ...]) -> None:
    """Check the DESCRIPTOR and DIAG_COUNTER group invariants.

    Implements: SUB-GEN-060, SUB-GEN-070

    Exactly one group with role DESCRIPTOR and exactly one with role
    DIAG_COUNTER; the descriptor group has DESCRIPTOR_SLOT_COUNT members of
    DESCRIPTOR_SIZE_BYTES each.

    Args:
        config: Parsed config.
        cells: Expanded cells.

    Raises:
        ModelError: If an invariant is violated.
    """
    groups_path = _config_path(config.root, "REGISTER_GROUPS")
    # Groups are found by role, not by name; exactly one DESCRIPTOR and exactly
    # one DIAG_COUNTER group are required (Group expansion; Statik dogrulama,
    # Turetilmis model, exit 3).
    descriptor_indices: list[int] = []
    diag_group_count = 0
    for index, group in enumerate(config.register_groups):
        if group.role == "DESCRIPTOR":
            descriptor_indices.append(index)
        elif group.role == "DIAG_COUNTER":
            diag_group_count += 1
    if len(descriptor_indices) != 1:
        raise ModelError(
            groups_path,
            "exactly one group with role DESCRIPTOR is required, found "
            f"{len(descriptor_indices)}",
        )
    if diag_group_count != 1:
        raise ModelError(
            groups_path,
            "exactly one group with role DIAG_COUNTER is required, found "
            f"{diag_group_count}",
        )
    descriptor_index = descriptor_indices[0]
    descriptor_group = config.register_groups[descriptor_index]
    group_path = _config_path(groups_path, descriptor_index)
    # The expanded slot count (count or len(member_names)) is fixed to 8 and every
    # slot is 8 bytes, independent of the config (Group expansion, DESCRIPTOR).
    members = [cell for cell in cells if cell.group_name == descriptor_group.name]
    if len(members) != DESCRIPTOR_SLOT_COUNT:
        raise ModelError(
            group_path,
            f"descriptor group must expand to {DESCRIPTOR_SLOT_COUNT} slots, "
            f"found {len(members)}",
        )
    for member in members:
        if member.reg.size_bytes != DESCRIPTOR_SIZE_BYTES:
            raise ModelError(
                member.config_path,
                f"descriptor slot {member.reg.name} must be "
                f"{DESCRIPTOR_SIZE_BYTES} bytes, found {member.reg.size_bytes}",
            )


def _validate_register_layout(
    cells: tuple[ExpandedCell, ...], system: SystemConfig
) -> None:
    """Check the derived register layout.

    Implements: SUB-GEN-060, SUB-GEN-064

    Rejects cells beyond ``reg_map_size_bytes``, overlapping cells or group
    members (including ``stride < size``), numeric resets that do not fit the
    cell width, and field errors from ``_validate_cell_fields``.

    Args:
        cells: Expanded cells.
        system: Validated system config.

    Raises:
        ModelError: For map overflow, overlap or reset overflow.
    """
    for cell in cells:
        reg = cell.reg
        end = reg.address + reg.size_bytes
        # Every cell must lie inside the REG window of reg_map_size_bytes
        # (Statik dogrulama, Turetilmis model: harita tasmasi).
        if end > system.reg_map_size_bytes:
            raise ModelError(
                cell.config_path,
                f"cell {reg.name} ends at {end:#06x} beyond the register map "
                f"size {system.reg_map_size_bytes:#06x}",
            )
        _validate_cell_fields(cell)
        # A numeric reset must fit W = 8 * size_bytes bits (reset tasmasi).
        if isinstance(reg.reset, int) and reg.reset >= 1 << (8 * reg.size_bytes):
            raise ModelError(
                cell.config_path,
                f"reset {reg.reset:#x} of cell {reg.name} does not fit "
                f"{8 * reg.size_bytes} bits",
            )
    # Cells and group members must not overlap; with address order any stride
    # smaller than size or any group collision shows as an overlap of neighbours
    # (Group expansion, Uye adresi: stride>=size; grup ortusmesi).
    ordered = sorted(cells, key=lambda item: item.reg.address)
    for index in range(1, len(ordered)):
        previous = ordered[index - 1]
        current = ordered[index]
        previous_end = previous.reg.address + previous.reg.size_bytes
        if previous_end > current.reg.address:
            raise ModelError(
                current.config_path,
                f"cell {current.reg.name} at {current.reg.address:#06x} overlaps "
                f"cell {previous.reg.name} ending at {previous_end:#06x}",
            )


def _validate_cell_fields(cell: ExpandedCell) -> None:
    """Check that the fields of one cell neither overlap nor leave the cell.

    Implements: SUB-GEN-064

    Args:
        cell: Expanded cell.

    Raises:
        ModelError: For field overlap or ``msb >= 8 * size_bytes``.
    """
    width_bits = 8 * cell.reg.size_bytes
    occupied = 0
    for index, field in enumerate(cell.reg.fields):
        field_path = _config_path(cell.config_path, "fields", index)
        # Field model: msb = lsb + width - 1 must stay inside the cell and field
        # masks ((1 << width) - 1) << lsb must not overlap (Field modeli).
        msb = field.lsb + field.width - 1
        if msb >= width_bits:
            raise ModelError(
                field_path,
                f"field {field.name} msb {msb} is outside the {width_bits}-bit "
                f"cell {cell.reg.name}",
            )
        field_mask = ((1 << field.width) - 1) << field.lsb
        if field_mask & occupied:
            raise ModelError(
                field_path,
                f"field {field.name} overlaps another field of cell {cell.reg.name}",
            )
        occupied |= field_mask


def _descriptor_layout(cells: tuple[CellModel, ...]) -> DescriptorLayout:
    """Derive the effective descriptor layout from the DESCRIPTOR role cells.

    Implements: SUB-GEN-056, SYS-CRC-009

    ``hole_free_64`` uses ``_span_is_hole_free`` from the slot 0 address over
    DESCRIPTOR_TABLE_BYTES.

    Args:
        cells: Normalized registry.

    Returns:
        DescriptorLayout.
    """
    # Slots are the expanded DESCRIPTOR group members; with a positive stride
    # the address order equals the slot order (Group expansion, DESCRIPTOR).
    slots = tuple(
        sorted(
            (
                cell
                for cell in cells
                if cell.role == "DESCRIPTOR" and cell.member_index is not None
            ),
            key=lambda item: item.address,
        )
    )
    first = slots[0]
    # The stride is the address distance of consecutive members
    # (base_address + i * stride_bytes); a single slot has no distance.
    stride = slots[1].address - first.address if len(slots) > 1 else first.size_bytes
    # The single 64-byte table write needs the descriptor slots themselves to
    # cover base..base+64 without a hole; a gap left by stride>size fails it
    # (telemetry_interface_spec.md, Profil degistirme proseduru).
    hole_free = _span_is_hole_free(slots, first.address, DESCRIPTOR_TABLE_BYTES)
    return DescriptorLayout(
        base=first.address,
        stride=stride,
        count=len(slots),
        size_bytes=first.size_bytes,
        hole_free_64=hole_free,
        fields=first.fields,
    )


def _diagnostic_layout(cells: tuple[CellModel, ...]) -> DiagnosticLayout:
    """Derive the effective DIAG_COUNTER layout.

    Implements: SUB-GEN-060

    ``full64_hole_free`` uses ``_span_is_hole_free`` from the slot 0 address
    over FULL64_DIAG_BYTES.

    Args:
        cells: Normalized registry.

    Returns:
        DiagnosticLayout.
    """
    # Slots are the DIAG_COUNTER group members in member_names order; with a
    # positive stride the address order equals the slot order (Group expansion).
    slots = tuple(
        sorted(
            (
                cell
                for cell in cells
                if cell.role == "DIAG_COUNTER" and cell.member_index is not None
            ),
            key=lambda item: item.address,
        )
    )
    first = slots[0]
    # The stride is the address distance of consecutive members
    # (base_address + i * stride_bytes); a single slot has no distance.
    stride = slots[1].address - first.address if len(slots) > 1 else first.size_bytes
    # Full64 diagnostic read needs a hole-free 64-byte span of diagnostic cells
    # from the group base ending on a cell bound (Paket, CRC ve ornek
    # yardimcilari, Full64 diagnostic GET_REG).
    hole_free = _span_is_hole_free(slots, first.address, FULL64_DIAG_BYTES)
    return DiagnosticLayout(
        base=first.address,
        stride=stride,
        size_bytes=first.size_bytes,
        count=len(slots),
        full64_hole_free=hole_free,
    )


def _span_is_hole_free(cells: tuple[CellModel, ...], start: int, length: int) -> bool:
    """Tell whether a REG span is covered by consecutive whole cells.

    Implements: SUB-GEN-056, SUB-GEN-060

    Args:
        cells: Normalized registry.
        start: First native address of the span.
        length: Span length in bytes.

    Returns:
        True if the span starts and ends on cell bounds and has no hole.
    """
    if length <= 0:
        return False
    end = start + length
    cursor = start
    # Walk the cells in address order: each next cell must start exactly where
    # the covered part ends, so the span starts on a cell bound, has no hole and
    # must end exactly on a cell bound (Full64 and descriptor layout conditions).
    for cell in sorted(cells, key=lambda item: item.address):
        cell_end = cell.address + cell.size_bytes
        if cell_end <= cursor:
            continue
        if cell.address != cursor:
            return False
        cursor = cell_end
        if cursor >= end:
            return cursor == end
    return False


def _crc16_reference_bitwise(data: bytes) -> int:
    """Compute CRC-16/CCITT-FALSE bit by bit as an independent reference.

    Implements: SUB-GEN-022

    Uses literal standard parameters (poly 0x1021, init 0xFFFF, no reflection,
    xorout 0) and no code shared with ``crc16_ccitt_false``.

    Args:
        data: Input bytes.

    Returns:
        The 16-bit CRC value.
    """
    # Bit-serial reference with literal CRC-16/CCITT-FALSE parameters (poly
    # 0x1021, init 0xFFFF, refin/refout false, xorout 0x0000); it shares no code
    # or table with crc16_ccitt_false so the check vector is independent evidence
    # (communication_artifact_generator.md, Paket, CRC ve ornek yardimcilari).
    crc = 0xFFFF
    for byte in data:
        for bit in range(7, -1, -1):
            # MSB-first: feedback is the register MSB xor the next input bit.
            feedback = ((crc >> 15) & 1) ^ ((byte >> bit) & 1)
            crc = (crc << 1) & 0xFFFF
            if feedback:
                crc ^= 0x1021
    # xorout is 0x0000, so the final register value is the result.
    return crc


def _not_applicable(
    operation: str, condition_name: str, required_value: str, effective_value: str
) -> NotApplicableInfo:
    """Create a ``bu profilde uygulanamaz`` record.

    Implements: MOD-GEN-027

    Args:
        operation: Operation name.
        condition_name: Ceiling or condition name.
        required_value: Required minimum value or span property.
        effective_value: Effective model value(s).

    Returns:
        NotApplicableInfo.
    """
    return NotApplicableInfo(
        operation=operation,
        condition_name=condition_name,
        required_value=required_value,
        effective_value=effective_value,
    )


def _build_basic_examples(model: NormalizedModel) -> tuple[ExampleRecord, ...]:
    """Build the SET_RAM, GET_RAM, MODE SET and PROTOCOL_VERSION GET examples.

    Implements: MOD-GEN-027, SUB-GEN-022

    Conditions: max_set_ram_bytes >= 8, max_get_ram_bytes >= 8,
    max_set_reg_bytes >= 4 (MODE role cell) and max_get_reg_bytes >= 4
    (PROTOCOL_VERSION role cell, response payload VERSION_WORD). Normal mode:
    first RAM block, OFFSET 0, LENGTH 8, SET payload EXAMPLE_RAM_WORD, MODE
    value MODE_EXAMPLE_VALUE. DEMO mode reproduces the DEMO reference frames:
    GET_RAM OFFSET DEMO_RAM_EXAMPLE_OFFSET LENGTH DEMO_GET_RAM_EXAMPLE_LENGTH,
    SET_RAM OFFSET DEMO_RAM_EXAMPLE_OFFSET with DEMO_SET_RAM_EXAMPLE_PAYLOAD,
    MODE value DEMO_MODE_EXAMPLE_VALUE. An unmet branch gets a
    ``_not_applicable`` record and no request or response hex.

    Args:
        model: Normalized model.

    Returns:
        Four example records.
    """
    limits = model.service_limits
    directions = PROTOCOL_SPEC["directions"]
    commands = PROTOCOL_SPEC["commands"]
    to_fpga = directions["HOST_TO_FPGA"]
    to_host = directions["FPGA_TO_HOST"]
    byte_order = PROTOCOL_SPEC["byte_order"]
    reg_region = PROTOCOL_SPEC["reg_region_code"]
    reg_alias = PROTOCOL_SPEC["reg_alias_code"]
    addr_bits = model.system.addr_width
    # The first RAM block (region-major, alias declaration order) is the example
    # target; the wire REGION and ALIAS bytes are the ASCII codes of the block.
    block = model.ram_blocks[0]
    region_code = ord(block.region_code)
    alias_code = ord(block.alias_code)
    ram_target = (
        ("REGION", f"{block.region_name} ({block.region_code})"),
        ("ALIAS", f"{block.alias_name} ({block.alias_code})"),
    )
    # The 64-bit word 0x1122334455667788 is sent as 11 22 .. 88 in ascending
    # byte address order (adresleme_ve_namespace_mimarisi.md, Byte duzeni).
    ram_word = EXAMPLE_RAM_WORD.to_bytes(RAM_WORD_BYTES, byte_order)
    set_offset = 0
    set_payload = ram_word
    get_offset = 0
    get_length = EXAMPLE_MIN_RAM_BYTES
    mode_value = MODE_EXAMPLE_VALUE
    if model.demo:
        # DEMO reference frames (crc_and_examples_spec.md, DEMO referans
        # frameleri) are recomputed from the DEMO model. The 16-byte SET_RAM
        # frame is only used when its ceiling and alias allow it; otherwise the
        # legal 8-byte example is kept (generator spec, ornek kapasite tablosu).
        mode_value = DEMO_MODE_EXAMPLE_VALUE
        get_length = DEMO_GET_RAM_EXAMPLE_LENGTH
        if DEMO_RAM_EXAMPLE_OFFSET + get_length <= block.size_bytes:
            get_offset = DEMO_RAM_EXAMPLE_OFFSET
        demo_set_length = len(DEMO_SET_RAM_EXAMPLE_PAYLOAD)
        if (
            demo_set_length <= limits.max_set_ram_bytes
            and DEMO_RAM_EXAMPLE_OFFSET + demo_set_length <= block.size_bytes
        ):
            set_offset = DEMO_RAM_EXAMPLE_OFFSET
            set_payload = DEMO_SET_RAM_EXAMPLE_PAYLOAD
    # The GET_RAM response payload repeats the example word for every 8-byte
    # word of LENGTH; RAM content stays an opaque 64-bit bit pattern.
    get_payload = ram_word * (get_length // RAM_WORD_BYTES)
    # Each of the four branches is evaluated independently; an unmet ceiling only
    # makes that example not applicable (generator spec, ornek kapasite tablosu).
    set_request: bytes | None = None
    set_na: NotApplicableInfo | None = None
    if limits.max_set_ram_bytes >= EXAMPLE_MIN_RAM_BYTES:
        set_request = encode_frame(
            to_fpga,
            commands["SET_RAM"],
            region_code,
            alias_code,
            set_offset,
            len(set_payload),
            set_payload,
        )
    else:
        set_na = _not_applicable(
            "SET_RAM",
            "max_set_ram_bytes",
            f"{EXAMPLE_MIN_RAM_BYTES} byte",
            f"{limits.max_set_ram_bytes} byte",
        )
    # GET request and response are published or suppressed together.
    get_request: bytes | None = None
    get_response: bytes | None = None
    get_na: NotApplicableInfo | None = None
    if limits.max_get_ram_bytes >= EXAMPLE_MIN_RAM_BYTES:
        get_request = encode_frame(
            to_fpga,
            commands["GET_RAM"],
            region_code,
            alias_code,
            get_offset,
            get_length,
            b"",
        )
        get_response = encode_frame(
            to_host,
            commands["GET_RAM"],
            region_code,
            alias_code,
            get_offset,
            get_length,
            get_payload,
        )
    else:
        get_na = _not_applicable(
            "GET_RAM",
            "max_get_ram_bytes",
            f"{EXAMPLE_MIN_RAM_BYTES} byte",
            f"{limits.max_get_ram_bytes} byte",
        )
    # MODE SET and PROTOCOL_VERSION GET apply to the statically validated 4-byte
    # role cells; a too small REG ceiling only makes the example not applicable
    # and never rejects the profile (generator spec, ornek kapasite tablosu).
    mode_cell = next((cell for cell in model.cells if cell.role == "MODE"), None)
    mode_request: bytes | None = None
    mode_na: NotApplicableInfo | None = None
    mode_choices: tuple[tuple[str, str], ...] = (("MODE", str(mode_value)),)
    if limits.max_set_reg_bytes < EXAMPLE_MIN_ROLE_REG_BYTES:
        mode_na = _not_applicable(
            "MODE SET",
            "max_set_reg_bytes",
            f"{EXAMPLE_MIN_ROLE_REG_BYTES} byte",
            f"{limits.max_set_reg_bytes} byte",
        )
    elif mode_cell is None:
        mode_na = _not_applicable(
            "MODE SET",
            "MODE rol cell'i",
            f"{FIXED_ROLE_SIZE_BYTES} byte'lık MODE rol cell'i",
            "yok",
        )
    else:
        mode_request = encode_frame(
            to_fpga,
            commands["SET_REG"],
            reg_region,
            reg_alias,
            mode_cell.address,
            mode_cell.size_bytes,
            mode_value.to_bytes(mode_cell.size_bytes, byte_order),
        )
    if mode_cell is not None:
        mode_choices = (
            ("OFFSET", _hex_value(mode_cell.address, addr_bits)),
            ("LENGTH", str(mode_cell.size_bytes)),
            ("MODE", str(mode_value)),
        )
    version_cell = next(
        (cell for cell in model.cells if cell.role == "PROTOCOL_VERSION"), None
    )
    version_request: bytes | None = None
    version_response: bytes | None = None
    version_na: NotApplicableInfo | None = None
    version_choices: tuple[tuple[str, str], ...] = ()
    if limits.max_get_reg_bytes < EXAMPLE_MIN_ROLE_REG_BYTES:
        version_na = _not_applicable(
            "PROTOCOL_VERSION GET",
            "max_get_reg_bytes",
            f"{EXAMPLE_MIN_ROLE_REG_BYTES} byte",
            f"{limits.max_get_reg_bytes} byte",
        )
    elif version_cell is None:
        version_na = _not_applicable(
            "PROTOCOL_VERSION GET",
            "PROTOCOL_VERSION rol cell'i",
            f"{FIXED_ROLE_SIZE_BYTES} byte'lık PROTOCOL_VERSION rol cell'i",
            "yok",
        )
    else:
        # The predefined version answer carries the real VERSION_WORD
        # (generator spec, Paket, CRC ve ornek yardimcilari).
        version_request = encode_frame(
            to_fpga,
            commands["GET_REG"],
            reg_region,
            reg_alias,
            version_cell.address,
            version_cell.size_bytes,
            b"",
        )
        version_response = encode_frame(
            to_host,
            commands["GET_REG"],
            reg_region,
            reg_alias,
            version_cell.address,
            version_cell.size_bytes,
            model.version_word.to_bytes(version_cell.size_bytes, byte_order),
        )
    if version_cell is not None:
        version_choices = (
            ("OFFSET", _hex_value(version_cell.address, addr_bits)),
            ("LENGTH", str(version_cell.size_bytes)),
        )
    set_choices = (
        *ram_target,
        ("OFFSET", _hex_value(set_offset, addr_bits)),
        ("LENGTH", str(len(set_payload))),
        ("PAYLOAD", _format_hex_bytes(set_payload)),
    )
    get_choices = (
        *ram_target,
        ("OFFSET", _hex_value(get_offset, addr_bits)),
        ("LENGTH", str(get_length)),
    )
    version_hex = _hex_value(model.version_word, FIXED_ROLE_SIZE_BYTES * 8)
    get_effect = "Cevap: aynı REGION, ALIAS, OFFSET ve LENGTH ile GET_RAM yanıtı."
    version_effect = f"Cevap: payload'u VERSION_WORD {version_hex} olan GET_REG yanıtı."
    ram_warning = f"RAM verisi: {OPAQUE_PAYLOAD_TEXT}."
    version_warning = "Sürüm word'ü yayın protocol_version değerinden türetilir."
    return (
        ExampleRecord(
            example_id="basic_set_ram",
            operation="SET_RAM",
            purpose="RAM alias'ına veri yazma.",
            user_choices=set_choices,
            request=set_request,
            response=None,
            expected_effect=SET_RESPONSE_TEXT,
            warning=SET_NOTE_TEXT,
            not_applicable=set_na,
        ),
        ExampleRecord(
            example_id="basic_get_ram",
            operation="GET_RAM",
            purpose="RAM alias'ından veri okuma.",
            user_choices=get_choices,
            request=get_request,
            response=get_response,
            expected_effect=get_effect,
            warning=ram_warning,
            not_applicable=get_na,
        ),
        ExampleRecord(
            example_id="basic_mode_set",
            operation="MODE SET",
            purpose="Telemetry çalışma modunu ayarlama.",
            user_choices=mode_choices,
            request=mode_request,
            response=None,
            expected_effect=SET_RESPONSE_TEXT,
            warning=SET_NOTE_TEXT,
            not_applicable=mode_na,
        ),
        ExampleRecord(
            example_id="basic_protocol_version_get",
            operation="PROTOCOL_VERSION GET",
            purpose="İlk PROTOCOL_VERSION okuması.",
            user_choices=version_choices,
            request=version_request,
            response=version_response,
            expected_effect=version_effect,
            warning=version_warning,
            not_applicable=version_na,
        ),
    )


def _build_limit_examples(model: NormalizedModel) -> tuple[ExampleRecord, ...]:
    """Build minimum and maximum legal GET_RAM length examples.

    Implements: SUB-GEN-022, MOD-GEN-027

    Minimum is LENGTH 8; maximum is the largest multiple of 8 not above
    min(max_get_ram_bytes, largest alias size). Both need max_get_ram_bytes
    >= 8, otherwise they are not-applicable records.

    Args:
        model: Normalized model.

    Returns:
        Minimum and maximum example records.
    """
    limits = model.service_limits
    ceiling = limits.max_get_ram_bytes
    to_fpga = PROTOCOL_SPEC["directions"]["HOST_TO_FPGA"]
    to_host = PROTOCOL_SPEC["directions"]["FPGA_TO_HOST"]
    get_ram = PROTOCOL_SPEC["commands"]["GET_RAM"]
    operations = (
        ("GET_RAM_MIN_LENGTH", "GET_RAM en küçük LENGTH"),
        ("GET_RAM_MAX_LENGTH", "GET_RAM en büyük LENGTH"),
    )
    purpose = "GET_RAM için legal LENGTH sınırını gösterir."
    # Both examples carry at least one 64-bit word, so the GET_RAM ceiling must be
    # at least EXAMPLE_MIN_RAM_BYTES. Otherwise each branch is only a
    # not-applicable record and the profile stays legal
    # (communication_artifact_generator.md, Paket, CRC ve ornek yardimcilari).
    if ceiling < EXAMPLE_MIN_RAM_BYTES:
        return tuple(
            ExampleRecord(
                example_id=example_id,
                operation=operation,
                purpose=purpose,
                user_choices=(),
                request=None,
                response=None,
                expected_effect="",
                warning="",
                not_applicable=_not_applicable(
                    operation,
                    "max_get_ram_bytes",
                    str(EXAMPLE_MIN_RAM_BYTES),
                    str(ceiling),
                ),
            )
            for example_id, operation in operations
        )
    first_block = model.ram_blocks[0]
    largest = max(model.aliases, key=lambda item: item.size_bytes)
    largest_block = next(
        block for block in model.ram_blocks if block.alias_name == largest.name
    )
    # The maximum LENGTH is the largest whole-word length inside both the GET_RAM
    # ceiling and the alias, so the span stays inside one block (LENGTH must be a
    # positive multiple of 8 within the service ceiling).
    usable = min(ceiling, largest.size_bytes)
    max_length = usable - usable % RAM_WORD_BYTES
    word = EXAMPLE_RAM_WORD.to_bytes(RAM_WORD_BYTES, "big")
    cases = (
        (operations[0], first_block, RAM_WORD_BYTES),
        (operations[1], largest_block, max_length),
    )
    expected_effect = "FPGA, LENGTH byte payload taşıyan GET_RAM yanıtı döndürür."
    warning = f"Yanıt payload'ı örnek veridir; RAM verisi: {OPAQUE_PAYLOAD_TEXT}."
    records: list[ExampleRecord] = []
    for (example_id, operation), block, length in cases:
        region = ord(block.region_code)
        alias = ord(block.alias_code)
        payload = word * (length // RAM_WORD_BYTES)
        request = encode_frame(to_fpga, get_ram, region, alias, 0, length, b"")
        response = encode_frame(to_host, get_ram, region, alias, 0, length, payload)
        records.append(
            ExampleRecord(
                example_id=example_id,
                operation=operation,
                purpose=purpose,
                user_choices=(
                    ("REGION", f"{block.region_name} ({block.region_code})"),
                    ("ALIAS", f"{block.alias_name} ({block.alias_code})"),
                    ("OFFSET", _hex_value(0, 16)),
                    ("LENGTH", str(length)),
                ),
                request=request,
                response=response,
                expected_effect=expected_effect,
                warning=warning,
            )
        )
    return tuple(records)


def _build_descriptor_write_example(model: NormalizedModel) -> ExampleRecord:
    """Build the single 64-byte descriptor table SET_REG example.

    Implements: SUB-GEN-056, SYS-CRC-009

    Needs max_set_reg_bytes >= 64 and a hole-free 64-byte descriptor layout;
    the GET ceiling is not a condition. Payload: DESC_0 enabled on the first
    RAM block (LENGTH 8), DESC_1 enabled on PROTOCOL_VERSION (LENGTH 4), other
    slots 0. Ceiling failure names max_set_reg_bytes, 64 and the effective
    value; layout failure names DESCRIPTOR_LAYOUT_CONDITION_NAME, the
    hole-free 64-byte span requirement and base, stride and size. No reduced
    variant; the card does not promise a full setup.

    Args:
        model: Normalized model.

    Returns:
        Example record.

    Raises:
        EmitterError: If the descriptor fields ENABLE, SOURCE or LENGTH are
            missing or no telemetry readable PROTOCOL_VERSION cell exists.
    """
    example_id = "DESCRIPTOR_TABLE_SET_REG"
    operation = f"SET_REG descriptor tablosu ({DESCRIPTOR_TABLE_BYTES} byte)"
    purpose = (
        "Sekiz descriptor slotunun tamamını tek "
        f"{DESCRIPTOR_TABLE_BYTES} byte'lık SET_REG işlemiyle yazar."
    )
    no_full_setup = (
        "Bu tek yazma örneği, tam descriptor kurulumunun ve aktif geri okumanın "
        "başarılı olacağını göstermez."
    )
    layout = model.descriptor_layout
    limit = model.service_limits.max_set_reg_bytes
    base_hex = _hex_value(layout.base, 16)
    # Single write rule (Paket, CRC ve ornek yardimcilari): the SET_REG ceiling is
    # evaluated first, then the hole-free 64-byte layout; the GET ceiling is not a
    # condition and no reduced variant is produced.
    not_applicable: NotApplicableInfo | None = None
    if limit < DESCRIPTOR_TABLE_BYTES:
        not_applicable = _not_applicable(
            operation,
            "max_set_reg_bytes",
            f"{DESCRIPTOR_TABLE_BYTES} byte",
            str(limit),
        )
    elif not layout.hole_free_64:
        not_applicable = _not_applicable(
            operation,
            DESCRIPTOR_LAYOUT_CONDITION_NAME,
            f"hole içermeyen tek {DESCRIPTOR_TABLE_BYTES} byte'lık span",
            f"base {base_hex}, stride {layout.stride}, size {layout.size_bytes}",
        )
    if not_applicable is not None:
        return ExampleRecord(
            example_id=example_id,
            operation=operation,
            purpose=purpose,
            user_choices=(),
            request=None,
            response=None,
            expected_effect=no_full_setup,
            warning=SET_NOTE_TEXT,
            not_applicable=not_applicable,
        )
    fields_by_name = {field.name: field for field in layout.fields}
    missing = [
        name for name in ("ENABLE", "SOURCE", "LENGTH") if name not in fields_by_name
    ]
    if missing:
        raise EmitterError(
            "model.descriptor_layout.fields",
            f"descriptor fields missing: {', '.join(missing)}",
        )
    version_cell = next(
        (cell for cell in model.cells if cell.role == "PROTOCOL_VERSION"), None
    )
    if version_cell is None or version_cell.telemetry_source_addr is None:
        raise EmitterError("model.cells", "no telemetry readable PROTOCOL_VERSION cell")
    first_block = model.ram_blocks[0]
    # Payload: slot 0 enabled on the first RAM block with one 64-bit word
    # (LENGTH 8), slot 1 enabled on the PROTOCOL_VERSION cell with its width
    # (LENGTH 4), every other slot 0 (disabled).
    sources = (
        (first_block.telemetry_source_base, RAM_WORD_BYTES),
        (version_cell.telemetry_source_addr, version_cell.size_bytes),
    )
    enable_lsb = fields_by_name["ENABLE"].lsb
    source_lsb = fields_by_name["SOURCE"].lsb
    length_lsb = fields_by_name["LENGTH"].lsb
    payload = bytearray()
    choices: list[tuple[str, str]] = [
        ("OFFSET", base_hex),
        ("LENGTH", str(DESCRIPTOR_TABLE_BYTES)),
    ]
    for slot in range(layout.count):
        value = 0
        if slot < len(sources):
            source, source_length = sources[slot]
            # Descriptor encoding from the model fields: ENABLE bit, SOURCE and
            # LENGTH at their lsb positions (Concrete REG katalogu, DESC).
            value = (
                (1 << enable_lsb)
                | (source << source_lsb)
                | (source_length << length_lsb)
            )
        # Native register byte order: base+0 carries the most significant byte,
        # so the first byte holds ENABLE in its bit0 (adresleme, Byte duzeni).
        payload += value.to_bytes(layout.size_bytes, "big")
        choices.append((f"slot {slot}", _hex_value(value, 8 * layout.size_bytes)))
    # REG requests use REGION=00, ALIAS=00 and the native address as OFFSET.
    request = encode_frame(
        PROTOCOL_SPEC["directions"]["HOST_TO_FPGA"],
        PROTOCOL_SPEC["commands"]["SET_REG"],
        PROTOCOL_SPEC["reg_region_code"],
        PROTOCOL_SPEC["reg_alias_code"],
        layout.base,
        len(payload),
        bytes(payload),
    )
    expected_effect = (
        f"{SET_RESPONSE_TEXT}. Slot 0 {first_block.region_name}/"
        f"{first_block.alias_name} RAM block'unu (LENGTH {RAM_WORD_BYTES}), slot 1 "
        f"{version_cell.name} cell'ini (LENGTH {version_cell.size_bytes}) "
        f"etkinleştirir; diğer slotlar disabled kalır. {no_full_setup}"
    )
    return ExampleRecord(
        example_id=example_id,
        operation=operation,
        purpose=purpose,
        user_choices=tuple(choices),
        request=request,
        response=None,
        expected_effect=expected_effect,
        warning=SET_NOTE_TEXT,
    )


def _build_full_setup_example(model: NormalizedModel) -> ExampleRecord:
    """Build the linked full descriptor setup and active readback example.

    Implements: SYS-CRC-009, SUB-GEN-056

    Needs max_set_reg_bytes >= 64, max_get_reg_bytes >= 64 and the hole-free
    descriptor layout; the expected effect uses TELEMETRY_REOPEN_TEXT. In a
    narrower profile it is a not-applicable record and no frame is shown as a
    successful full setup.

    Args:
        model: Normalized model.

    Returns:
        Example record.
    """
    limits = model.service_limits
    layout = model.descriptor_layout
    directions = PROTOCOL_SPEC["directions"]
    commands = PROTOCOL_SPEC["commands"]
    operation = "Bağlı tam descriptor kurulumu ve active readback"
    purpose = (
        "Descriptor tablosunu tek 64 byte'lık SET_REG ile kurmak, aktif tabloyu "
        "tek 64 byte'lık GET_REG ile tam geri okumak ve WINDOWED moduna dönmek."
    )
    base_hex = _hex_value(layout.base, 16)
    warning = (
        "Tek yazma örneğinin uygulanabilir olması tam kurulumun başarılı olacağı "
        "anlamına gelmez. " + _descriptor_setup_text(model)
    )
    # The linked setup needs both REG ceilings and the hole-free descriptor
    # layout together (crc_and_examples_spec.md, Tam hex uygulanabilirlik
    # kosullari); every unmet condition is listed in the single record.
    condition_names: list[str] = []
    required_values: list[str] = []
    effective_values: list[str] = []
    for limit_name, limit_value in (
        ("max_set_reg_bytes", limits.max_set_reg_bytes),
        ("max_get_reg_bytes", limits.max_get_reg_bytes),
    ):
        if limit_value < DESCRIPTOR_TABLE_BYTES:
            condition_names.append(limit_name)
            required_values.append(f"{DESCRIPTOR_TABLE_BYTES} byte")
            effective_values.append(f"{limit_name}={limit_value}")
    if not layout.hole_free_64:
        condition_names.append(DESCRIPTOR_LAYOUT_CONDITION_NAME)
        required_values.append("hole içermeyen tek 64 byte'lık span")
        effective_values.append(
            f"base {base_hex}, stride {layout.stride}, size {layout.size_bytes}"
        )
    if condition_names:
        # A narrower profile shows no frame, so nothing is presented as a
        # successful full setup (crc_and_examples_spec.md, Bagli tam descriptor
        # kurulumu ornegi).
        return ExampleRecord(
            example_id="full_descriptor_setup",
            operation=operation,
            purpose=purpose,
            user_choices=(),
            request=None,
            response=None,
            expected_effect=(
                "Bu profilde başarılı tam kurulum ve active readback vaat edilmez."
            ),
            warning=warning,
            not_applicable=_not_applicable(
                operation,
                "; ".join(condition_names),
                "; ".join(required_values),
                "; ".join(effective_values),
            ),
        )
    # Descriptor encoding uses the ENABLE, SOURCE and LENGTH lsb of the model
    # fields. Slot 0 reads one word of the first RAM block, slot 1 reads the
    # PROTOCOL_VERSION cell through its telemetry source address and the other
    # slots stay 0, the same table as the single descriptor write example.
    field_lsb = {field.name: field.lsb for field in layout.fields}
    slot_values = [0] * layout.count
    enable = 1 << field_lsb["ENABLE"]
    first_block = model.ram_blocks[0]
    slot_values[0] = (
        enable
        | (first_block.telemetry_source_base << field_lsb["SOURCE"])
        | (RAM_WORD_BYTES << field_lsb["LENGTH"])
    )
    version_cell = next(
        (cell for cell in model.cells if cell.role == "PROTOCOL_VERSION"), None
    )
    if (
        layout.count > 1
        and version_cell is not None
        and version_cell.telemetry_source_addr is not None
    ):
        slot_values[1] = (
            enable
            | (version_cell.telemetry_source_addr << field_lsb["SOURCE"])
            | (version_cell.size_bytes << field_lsb["LENGTH"])
        )
    byte_order = PROTOCOL_SPEC["byte_order"]
    table = b"".join(
        value.to_bytes(layout.size_bytes, byte_order) for value in slot_values
    )
    # Active readback is one GET_REG over the whole 64-byte table; REG requests
    # use REGION=00, ALIAS=00 and the native address as OFFSET.
    reg_region = PROTOCOL_SPEC["reg_region_code"]
    reg_alias = PROTOCOL_SPEC["reg_alias_code"]
    request = encode_frame(
        directions["HOST_TO_FPGA"],
        commands["GET_REG"],
        reg_region,
        reg_alias,
        layout.base,
        DESCRIPTOR_TABLE_BYTES,
        b"",
    )
    response = encode_frame(
        directions["FPGA_TO_HOST"],
        commands["GET_REG"],
        reg_region,
        reg_alias,
        layout.base,
        DESCRIPTOR_TABLE_BYTES,
        table,
    )
    mode_cell = next((cell for cell in model.cells if cell.role == "MODE"), None)
    mode_target = "MODE"
    if mode_cell is not None:
        mode_hex = _hex_value(mode_cell.address, 16)
        mode_target = f"MODE (OFFSET {mode_hex}, LENGTH {mode_cell.size_bytes})"
    user_choices = (
        ("Adım 1", f"SET_REG {mode_target} = 1 (FREE)"),
        ("Adım 2", f"SET_REG descriptor tablosu (OFFSET {base_hex}, LENGTH 64)"),
        ("Adım 3", f"GET_REG active readback (OFFSET {base_hex}, LENGTH 64)"),
        ("Adım 4", f"SET_REG {mode_target} = 0 (WINDOWED)"),
    )
    # The expected effect of the return to WINDOWED carries the shared telemetry
    # reopen rules (crc_and_examples_spec.md, beklenen etki).
    expected = (
        "Beklenen GET_REG yanıtı, kurulan aktif descriptor tablosunun 64 "
        "byte'ıdır. WINDOWED'a dönüş, periyodik fırsat üreten ve FREE (MODE=1) "
        "boyunca ilerleyen sayacın fazını başlatmaz ve sıfırlamaz. "
        + TELEMETRY_REOPEN_TEXT
    )
    return ExampleRecord(
        example_id="full_descriptor_setup",
        operation=operation,
        purpose=purpose,
        user_choices=user_choices,
        request=request,
        response=response,
        expected_effect=expected,
        warning=warning,
    )


def _build_full64_diagnostic_example(model: NormalizedModel) -> ExampleRecord:
    """Build the Full64 diagnostic GET_REG request and response example.

    Implements: MOD-GEN-027, SUB-GEN-022

    Needs max_get_reg_bytes >= 64 and ``diagnostic_layout.full64_hole_free``;
    OFFSET is the diagnostic base, LENGTH 64, response payload the reset
    values. Ceiling failure names max_get_reg_bytes, 64 and the effective
    value; layout failure names FULL64_LAYOUT_CONDITION_NAME, the span
    requirement and base, stride, size and member count. Request and response
    hex are suppressed together; no reduced span.

    Args:
        model: Normalized model.

    Returns:
        Example record.
    """
    limits = model.service_limits
    layout = model.diagnostic_layout
    commands = PROTOCOL_SPEC["commands"]
    byte_order = PROTOCOL_SPEC["byte_order"]
    reg_region = PROTOCOL_SPEC["reg_region_code"]
    reg_alias = PROTOCOL_SPEC["reg_alias_code"]
    addr_bits = model.system.addr_width
    operation = "Full64 diagnostic GET_REG"
    request: bytes | None = None
    response: bytes | None = None
    not_applicable: NotApplicableInfo | None = None
    # The ceiling is checked first; a layout failure is recorded even with enough
    # capacity. Request and response hex are suppressed together and the span is
    # never reduced (generator spec, Paket, CRC ve ornek yardimcilari, Full64).
    if limits.max_get_reg_bytes < FULL64_DIAG_BYTES:
        not_applicable = _not_applicable(
            operation,
            "max_get_reg_bytes",
            f"{FULL64_DIAG_BYTES} byte",
            f"{limits.max_get_reg_bytes} byte",
        )
    elif not layout.full64_hole_free:
        not_applicable = _not_applicable(
            operation,
            FULL64_LAYOUT_CONDITION_NAME,
            "diagnostic base'inden başlayan, hole içermeyen ve tam cell "
            "sınırlarında biten 64 byte'lık span",
            f"base {_hex_value(layout.base, addr_bits)}, stride {layout.stride}, "
            f"size {layout.size_bytes}, üye sayısı {layout.count}",
        )
    else:
        span_end = layout.base + FULL64_DIAG_BYTES
        # The hole-free span is covered by whole cells; each reset value is placed
        # big-endian so base+0 carries bits 31:24 (Byte duzeni).
        payload = b"".join(
            cell.reset.to_bytes(cell.size_bytes, byte_order)
            for cell in model.cells
            if layout.base <= cell.address < span_end
        )
        request = encode_frame(
            PROTOCOL_SPEC["directions"]["HOST_TO_FPGA"],
            commands["GET_REG"],
            reg_region,
            reg_alias,
            layout.base,
            FULL64_DIAG_BYTES,
            b"",
        )
        response = encode_frame(
            PROTOCOL_SPEC["directions"]["FPGA_TO_HOST"],
            commands["GET_REG"],
            reg_region,
            reg_alias,
            layout.base,
            FULL64_DIAG_BYTES,
            payload,
        )
    effect = "Cevap: 64 byte'lık GET_REG yanıtı; örnek payload reset değerleridir."
    warning = "Span reserved slotlar dahil tam cell sınırlarında okunur."
    return ExampleRecord(
        example_id="full64_diagnostic",
        operation=operation,
        purpose="Diagnostic grubunun ilk 64 byte'ını tek GET_REG ile okuma.",
        user_choices=(
            ("OFFSET", _hex_value(layout.base, addr_bits)),
            ("LENGTH", str(FULL64_DIAG_BYTES)),
        ),
        request=request,
        response=response,
        expected_effect=effect,
        warning=warning,
        not_applicable=not_applicable,
    )


def _build_nonzero_offset_ram_example(model: NormalizedModel) -> ExampleRecord:
    """Build the nonzero OFFSET GET_RAM example.

    Implements: MOD-GEN-027, SUB-GEN-022

    Needs max_get_ram_bytes >= 8 and an alias with size_bytes >=
    NONZERO_OFFSET_MIN_ALIAS_BYTES; uses that alias's first block with OFFSET
    NONZERO_OFFSET_EXAMPLE_OFFSET and LENGTH 8. No reduced variant.

    Args:
        model: Normalized model.

    Returns:
        Example record.
    """
    limits = model.service_limits
    commands = PROTOCOL_SPEC["commands"]
    byte_order = PROTOCOL_SPEC["byte_order"]
    addr_bits = model.system.addr_width
    operation = "Sıfır olmayan OFFSET'li GET_RAM"
    offset = NONZERO_OFFSET_EXAMPLE_OFFSET
    length = EXAMPLE_MIN_RAM_BYTES
    # First alias in declaration order that leaves room for a word after OFFSET 8
    # (generator spec, ornek kapasite tablosu: an alias with size_bytes >= 16).
    alias = next(
        (
            item
            for item in model.aliases
            if item.size_bytes >= NONZERO_OFFSET_MIN_ALIAS_BYTES
        ),
        None,
    )
    choices: tuple[tuple[str, str], ...] = (
        ("OFFSET", _hex_value(offset, addr_bits)),
        ("LENGTH", str(length)),
    )
    request: bytes | None = None
    response: bytes | None = None
    not_applicable: NotApplicableInfo | None = None
    if limits.max_get_ram_bytes < EXAMPLE_MIN_RAM_BYTES:
        not_applicable = _not_applicable(
            operation,
            "max_get_ram_bytes",
            f"{EXAMPLE_MIN_RAM_BYTES} byte",
            f"{limits.max_get_ram_bytes} byte",
        )
    elif alias is None:
        largest = max(item.size_bytes for item in model.aliases)
        not_applicable = _not_applicable(
            operation,
            f"size_bytes >= {NONZERO_OFFSET_MIN_ALIAS_BYTES} olan alias",
            f"en az bir alias'ta {NONZERO_OFFSET_MIN_ALIAS_BYTES} byte",
            f"en büyük alias boyutu {largest} byte",
        )
    else:
        alias_name = alias.name
        # The first block of the alias lies in the first region (region-major).
        ram_block = next(
            item for item in model.ram_blocks if item.alias_name == alias_name
        )
        region_code = ord(ram_block.region_code)
        alias_code = ord(ram_block.alias_code)
        payload = EXAMPLE_RAM_WORD.to_bytes(RAM_WORD_BYTES, byte_order)
        choices = (
            ("REGION", f"{ram_block.region_name} ({ram_block.region_code})"),
            ("ALIAS", f"{ram_block.alias_name} ({ram_block.alias_code})"),
            *choices,
        )
        request = encode_frame(
            PROTOCOL_SPEC["directions"]["HOST_TO_FPGA"],
            commands["GET_RAM"],
            region_code,
            alias_code,
            offset,
            length,
            b"",
        )
        response = encode_frame(
            PROTOCOL_SPEC["directions"]["FPGA_TO_HOST"],
            commands["GET_RAM"],
            region_code,
            alias_code,
            offset,
            length,
            payload,
        )
    effect = "Cevap: aynı REGION, ALIAS, OFFSET ve LENGTH ile GET_RAM yanıtı."
    return ExampleRecord(
        example_id="nonzero_offset_ram",
        operation=operation,
        purpose="Alias içinde sıfırdan farklı OFFSET ile okuma.",
        user_choices=choices,
        request=request,
        response=response,
        expected_effect=effect,
        warning=f"RAM verisi: {OPAQUE_PAYLOAD_TEXT}.",
        not_applicable=not_applicable,
    )


def _build_mixed_telemetry_example(model: NormalizedModel) -> ExampleRecord:
    """Build the mixed RAM/REG telemetry frame example.

    Implements: MOD-GEN-027, SUB-GEN-022

    RAM source: in DEMO the DEMO region/alias at DEMO_TELEMETRY_RAM_OFFSET with
    DEMO_TELEMETRY_RAM_LENGTH, otherwise the first RAM block at OFFSET 0 with
    LENGTH 8; REG source: PROTOCOL_VERSION cell, LENGTH 4. Needs both sources,
    total payload <= max_telemetry_payload_bytes and REG length <=
    max_get_reg_bytes. Frame uses TELEMETRY CMD with REGION, ALIAS and OFFSET
    from PROTOCOL_SPEC telemetry values.

    Args:
        model: Normalized model.

    Returns:
        Example record.
    """
    limits = model.service_limits
    max_payload = model.system.max_telemetry_payload_bytes
    byte_order = PROTOCOL_SPEC["byte_order"]
    addr_bits = model.system.addr_width
    operation = "Karışık RAM/REG telemetry"
    # RAM source: DEMO telemetry source of the DEMO set, otherwise the first RAM
    # block at OFFSET 0; REG source: PROTOCOL_VERSION cell (generator spec).
    block = model.ram_blocks[0]
    ram_offset = DEMO_TELEMETRY_RAM_OFFSET if model.demo else 0
    ram_length = DEMO_TELEMETRY_RAM_LENGTH if model.demo else EXAMPLE_MIN_RAM_BYTES
    ram_source = block.telemetry_source_base + ram_offset
    reg_cell = next(
        (
            cell
            for cell in model.cells
            if cell.role == "PROTOCOL_VERSION" and cell.telemetry_readable
        ),
        None,
    )
    choices: list[tuple[str, str]] = [
        ("RAM kaynağı", f"{block.region_name}/{block.alias_name}"),
        ("RAM SOURCE", _hex_value(ram_source, addr_bits)),
        ("RAM LENGTH", str(ram_length)),
    ]
    reg_length = 0
    if reg_cell is not None and reg_cell.telemetry_source_addr is not None:
        reg_length = reg_cell.size_bytes
        reg_source = reg_cell.telemetry_source_addr
        choices.append(("REG kaynağı", reg_cell.name))
        choices.append(("REG SOURCE", _hex_value(reg_source, addr_bits)))
        choices.append(("REG LENGTH", str(reg_length)))
    total = ram_length + reg_length
    response: bytes | None = None
    not_applicable: NotApplicableInfo | None = None
    # Conditions of the mixed telemetry branch: both sources exist, the total
    # payload fits max_telemetry_payload_bytes and the REG length fits
    # max_get_reg_bytes (generator spec, ornek kapasite tablosu).
    if ram_offset + ram_length > block.size_bytes:
        not_applicable = _not_applicable(
            operation,
            "telemetry RAM kaynağı",
            f"OFFSET {ram_offset} + LENGTH {ram_length} byte'ı içeren RAM bloğu",
            f"ilk RAM bloğu {block.size_bytes} byte",
        )
    elif reg_cell is None or reg_length == 0:
        not_applicable = _not_applicable(
            operation,
            "telemetry REG kaynağı",
            "telemetry ile okunabilen PROTOCOL_VERSION cell'i",
            "yok",
        )
    elif total > max_payload:
        not_applicable = _not_applicable(
            operation,
            "max_telemetry_payload_bytes",
            f"{total} byte",
            f"{max_payload} byte",
        )
    elif reg_length > limits.max_get_reg_bytes:
        not_applicable = _not_applicable(
            operation,
            "max_get_reg_bytes",
            f"{reg_length} byte",
            f"{limits.max_get_reg_bytes} byte",
        )
    else:
        ram_data = EXAMPLE_RAM_WORD.to_bytes(RAM_WORD_BYTES, byte_order)
        reg_data = reg_cell.reset.to_bytes(reg_length, byte_order)
        # Payload follows descriptor order: RAM source first, REG source second.
        payload = ram_data * (ram_length // RAM_WORD_BYTES) + reg_data
        response = encode_frame(
            PROTOCOL_SPEC["directions"]["FPGA_TO_HOST"],
            PROTOCOL_SPEC["commands"]["TELEMETRY"],
            PROTOCOL_SPEC["telemetry_region_code"],
            PROTOCOL_SPEC["telemetry_alias_code"],
            PROTOCOL_SPEC["telemetry_offset"],
            len(payload),
            payload,
        )
    effect = "FPGA'dan TELEMETRY frame'i; payload RAM ve REG kaynak verisini taşır."
    return ExampleRecord(
        example_id="mixed_telemetry",
        operation=operation,
        purpose="RAM ve REG kaynaklı telemetry payload'unu çözme.",
        user_choices=tuple(choices),
        request=None,
        response=response,
        expected_effect=effect,
        warning=f"RAM verisi: {OPAQUE_PAYLOAD_TEXT}.",
        not_applicable=not_applicable,
    )


def _build_invalid_examples(model: NormalizedModel) -> tuple[ExampleRecord, ...]:
    """Build invalid examples with correct CRC and a separate CRC error example.

    Implements: SUB-GEN-022, MOD-GEN-023

    Semantic cases (encoded with ``allow_invalid``): GET_RAM OFFSET 4 LENGTH 8,
    LENGTH 10, LENGTH 0, 16 bytes from the last 8 bytes of an alias, LENGTH
    above max_get_ram_bytes, GET_REG over a real hole of the model and MODE SET
    with value 2; plus one valid GET request with a corrupted CRC. Every case
    expects no response; cases that do not fit the profile are skipped.

    Args:
        model: Normalized model.

    Returns:
        Negative example records.
    """
    limits = model.service_limits
    ceiling = limits.max_get_ram_bytes
    commands = PROTOCOL_SPEC["commands"]
    to_fpga = PROTOCOL_SPEC["directions"]["HOST_TO_FPGA"]
    get_ram = commands["GET_RAM"]
    get_reg = commands["GET_REG"]
    set_reg = commands["SET_REG"]
    ram_commands = (commands["SET_RAM"], get_ram)
    block = model.ram_blocks[0]
    ram_ids = (ord(block.region_code), ord(block.alias_code))
    reg_ids = (PROTOCOL_SPEC["reg_region_code"], PROTOCOL_SPEC["reg_alias_code"])
    ram_choices = (
        ("REGION", f"{block.region_name} ({block.region_code})"),
        ("ALIAS", f"{block.alias_name} ({block.alias_code})"),
    )
    reg_choices = (
        ("REGION", _hex_value(reg_ids[0], 8)),
        ("ALIAS", _hex_value(reg_ids[1], 8)),
    )
    # Each spec: example_id, operation, purpose, CMD, OFFSET, LENGTH, payload.
    specs: list[tuple[Any, ...]] = []
    # OFFSET must be a multiple of the 8-byte RAM word; half a word is misaligned
    # while LENGTH stays one legal word (Paket, CRC ve ornek yardimcilari).
    misaligned_offset = RAM_WORD_BYTES // 2
    if ceiling >= RAM_WORD_BYTES:
        specs.append(
            (
                "INVALID_GET_RAM_OFFSET_ALIGN",
                "GET_RAM",
                "OFFSET 64-bit word sınırında değil.",
                get_ram,
                misaligned_offset,
                RAM_WORD_BYTES,
                b"",
            )
        )
    # LENGTH must be a multiple of 8; one word plus two bytes (10) is not.
    odd_length = RAM_WORD_BYTES + 2
    if ceiling >= odd_length:
        specs.append(
            (
                "INVALID_GET_RAM_LENGTH_ALIGN",
                "GET_RAM",
                "LENGTH 8'in katı değil.",
                get_ram,
                0,
                odd_length,
                b"",
            )
        )
    specs.append(
        (
            "INVALID_GET_RAM_LENGTH_ZERO",
            "GET_RAM",
            "LENGTH sıfır.",
            get_ram,
            0,
            0,
            b"",
        )
    )
    # Two words starting at the last word of the block cross the alias end; both
    # words fit the ceiling, so only the span is wrong.
    if ceiling >= 2 * RAM_WORD_BYTES:
        specs.append(
            (
                "INVALID_GET_RAM_SPAN_OVERRUN",
                "GET_RAM",
                "16 byte'lık okuma alias'ın son 8 byte'ından başlar, sonu aşar.",
                get_ram,
                block.size_bytes - RAM_WORD_BYTES,
                2 * RAM_WORD_BYTES,
                b"",
            )
        )
    # The next word multiple above the GET_RAM ceiling; the case is skipped when
    # it would not fit the 16-bit wire LENGTH field.
    above_ceiling = (ceiling // RAM_WORD_BYTES + 1) * RAM_WORD_BYTES
    if above_ceiling <= MAX_WIRE_LENGTH:
        specs.append(
            (
                "INVALID_GET_RAM_ABOVE_LIMIT",
                "GET_RAM",
                f"LENGTH max_get_ram_bytes ({ceiling}) değerini aşar.",
                get_ram,
                0,
                above_ceiling,
                b"",
            )
        )
    # The hole span example must use a real hole of the model: the first native
    # address range not covered by any cell (cells are sorted by address).
    hole_start: int | None = None
    hole_size = 0
    cursor = 0
    for cell in model.cells:
        if cell.address > cursor:
            hole_start = cursor
            hole_size = cell.address - cursor
            break
        cursor = max(cursor, cell.address + cell.size_bytes)
    else:
        if cursor < model.system.reg_map_size_bytes:
            hole_start = cursor
            hole_size = model.system.reg_map_size_bytes - cursor
    if hole_start is not None:
        hole_length = min(EXAMPLE_MIN_ROLE_REG_BYTES, hole_size)
        if limits.max_get_reg_bytes >= hole_length:
            specs.append(
                (
                    "INVALID_GET_REG_HOLE",
                    "GET_REG",
                    "GET_REG gerçek bir REG hole'unu okur.",
                    get_reg,
                    hole_start,
                    hole_length,
                    b"",
                )
            )
    # 2 is the first value outside the closed MODE enum {0: WINDOWED, 1: FREE}.
    invalid_mode_value = 2
    mode_cell = next((cell for cell in model.cells if cell.role == "MODE"), None)
    if mode_cell is not None and limits.max_set_reg_bytes >= mode_cell.size_bytes:
        specs.append(
            (
                "INVALID_MODE_VALUE",
                "SET_REG MODE",
                "MODE'a kapalı enum dışındaki 2 değeri yazılır.",
                set_reg,
                mode_cell.address,
                mode_cell.size_bytes,
                invalid_mode_value.to_bytes(mode_cell.size_bytes, "big"),
            )
        )
    records: list[ExampleRecord] = []
    for example_id, operation, purpose, cmd, offset, length, payload in specs:
        is_ram = cmd in ram_commands
        frame_region, frame_alias = ram_ids if is_ram else reg_ids
        choices = (
            *(ram_choices if is_ram else reg_choices),
            ("OFFSET", _hex_value(offset, 16)),
            ("LENGTH", str(length)),
        )
        # Semantic negatives keep a correct CRC; encode_frame skips only the
        # normal builder rules in the explicit negative example mode.
        frame = encode_frame(
            to_fpga,
            cmd,
            frame_region,
            frame_alias,
            offset,
            length,
            payload,
            allow_invalid=True,
        )
        records.append(
            ExampleRecord(
                example_id=example_id,
                operation=operation,
                purpose=purpose,
                user_choices=choices,
                request=frame,
                response=None,
                expected_effect="FPGA yanıt üretmez; istek reddedilir.",
                warning="Kasıtlı geçersiz örnek; CRC doğrudur.",
                negative=True,
            )
        )
    # The CRC error example is a valid GET request with exactly one CRC bit
    # flipped (bit 0 of the last CRC byte), so it differs from a legal frame
    # only in that bit (crc_and_examples_spec.md, Hata, ret, timeout ve
    # toparlanma).
    crc_source: tuple[Any, ...] | None = None
    if ceiling >= RAM_WORD_BYTES:
        crc_source = (get_ram, 0, RAM_WORD_BYTES)
    else:
        version_cell = next(
            (cell for cell in model.cells if cell.role == "PROTOCOL_VERSION"), None
        )
        version_size = version_cell.size_bytes if version_cell is not None else 0
        if version_cell is not None and limits.max_get_reg_bytes >= version_size:
            crc_source = (get_reg, version_cell.address, version_size)
    if crc_source is not None:
        crc_cmd, crc_offset, crc_length = crc_source
        crc_is_ram = crc_cmd in ram_commands
        crc_region, crc_alias = ram_ids if crc_is_ram else reg_ids
        valid = encode_frame(
            to_fpga, crc_cmd, crc_region, crc_alias, crc_offset, crc_length, b""
        )
        corrupted = valid[:-1] + bytes((valid[-1] ^ 0x01,))
        records.append(
            ExampleRecord(
                example_id="INVALID_CRC_ERROR",
                operation="GET_RAM" if crc_is_ram else "GET_REG",
                purpose="Geçerli GET isteğinin CRC'si bozulmuştur.",
                user_choices=(
                    *(ram_choices if crc_is_ram else reg_choices),
                    ("OFFSET", _hex_value(crc_offset, 16)),
                    ("LENGTH", str(crc_length)),
                ),
                request=corrupted,
                response=None,
                expected_effect="FPGA yanıt üretmez; CRC hatalı frame atılır.",
                warning="Kasıtlı CRC hatası örneği; diğer alanlar geçerlidir.",
                negative=True,
            )
        )
    return tuple(records)


def _example_crc_scopes(example: ExampleRecord) -> tuple[str, ...]:
    """Describe the CRC coverage of every published frame of an example.

    Implements: MOD-GEN-027, SUB-GEN-022

    Args:
        example: Example record.

    Returns:
        One text per published frame; empty if no frame is published.
    """
    sizes = PROTOCOL_SPEC["field_sizes"]
    crc_name = PROTOCOL_SPEC["crc"]["name"]
    header_size = sizes["HEADER"]
    texts: list[str] = []
    for label, frame in (("İstek", example.request), ("Yanıt", example.response)):
        if frame is None:
            continue
        # The CRC covers DIRECTION .. last payload byte; HEADER and the trailing
        # CRC bytes are outside the coverage (crc_and_examples_spec.md).
        crc_start = len(frame) - sizes["CRC"]
        texts.append(
            f"{label} CRC kapsamı ({crc_name}): byte index "
            f"{header_size}..{crc_start - 1} (DIRECTION'dan son payload "
            f"byte'ına); HEADER (0..{header_size - 1}) ve CRC byte'ları "
            f"({crc_start}..{len(frame) - 1}) hariçtir."
        )
    return tuple(texts)


def _example_preconditions(model: NormalizedModel, record: ExampleRecord) -> str:
    """Build the precondition text of an example from the model values.

    Implements: MOD-GEN-027, SYS-CRC-009

    Capacity and layout conditions repeat the applicability rules of the example
    capacity table with the effective normalized model values.

    Args:
        model: Normalized model.
        record: Example record.

    Returns:
        Precondition text of the example card.
    """
    limits = model.service_limits
    descriptor = model.descriptor_layout
    diagnostic = model.diagnostic_layout
    min_ram = EXAMPLE_MIN_RAM_BYTES
    min_reg = EXAMPLE_MIN_ROLE_REG_BYTES
    table = DESCRIPTOR_TABLE_BYTES
    full64 = FULL64_DIAG_BYTES

    def need(name: str, minimum: int, effective: int) -> str:
        """Format one ceiling condition.

        Args:
            name: Ceiling name.
            minimum: Required minimum in bytes.
            effective: Effective model value in bytes.

        Returns:
            Condition text.
        """
        return f"{name} >= {minimum} byte (etkin değer: {effective})"

    desc_base_hex = _hex_value(descriptor.base, 16)
    desc_state = LAYOUT_STATE_OK if descriptor.hole_free_64 else LAYOUT_STATE_FAIL
    descriptor_layout = (
        f"{DESCRIPTOR_LAYOUT_CONDITION_NAME}: hole içermeyen tek {table} "
        f"byte'lık span (base {desc_base_hex}, stride {descriptor.stride}, "
        f"size {descriptor.size_bytes}: {desc_state})"
    )
    diag_base_hex = _hex_value(diagnostic.base, 16)
    diag_state = LAYOUT_STATE_OK if diagnostic.full64_hole_free else LAYOUT_STATE_FAIL
    full64_layout = (
        f"{FULL64_LAYOUT_CONDITION_NAME}: diagnostic base'inden başlayan, hole "
        f"içermeyen, tam cell sınırlarında biten {full64} byte'lık "
        f"span (base {diag_base_hex}, stride {diagnostic.stride}, size "
        f"{diagnostic.size_bytes}, üye sayısı {diagnostic.count}: {diag_state})"
    )
    largest = max(alias.size_bytes for alias in model.aliases)
    set_ram = need("max_set_ram_bytes", min_ram, limits.max_set_ram_bytes)
    get_ram = need("max_get_ram_bytes", min_ram, limits.max_get_ram_bytes)
    set_mode = need("max_set_reg_bytes", min_reg, limits.max_set_reg_bytes)
    get_version = need("max_get_reg_bytes", min_reg, limits.max_get_reg_bytes)
    set_table = need("max_set_reg_bytes", table, limits.max_set_reg_bytes)
    get_table = need("max_get_reg_bytes", table, limits.max_get_reg_bytes)
    get_full64 = need("max_get_reg_bytes", full64, limits.max_get_reg_bytes)
    telemetry_limit = model.system.max_telemetry_payload_bytes
    conditions: dict[str, tuple[str, ...]] = {
        "basic_set_ram": (set_ram,),
        "basic_get_ram": (get_ram,),
        "basic_mode_set": (set_mode,),
        "basic_protocol_version_get": (get_version,),
        "GET_RAM_MIN_LENGTH": (get_ram,),
        "GET_RAM_MAX_LENGTH": (get_ram,),
        "DESCRIPTOR_TABLE_SET_REG": (set_table, descriptor_layout),
        "full_descriptor_setup": (set_table, get_table, descriptor_layout),
        "full64_diagnostic": (get_full64, full64_layout),
        "nonzero_offset_ram": (
            get_ram,
            f"en az bir alias size_bytes >= {NONZERO_OFFSET_MIN_ALIAS_BYTES} "
            f"(en büyük alias: {largest} byte)",
        ),
        "mixed_telemetry": (
            "geçerli telemetry RAM ve REG kaynakları",
            f"toplam payload <= max_telemetry_payload_bytes (etkin değer: "
            f"{telemetry_limit} byte)",
            f"REG kaynak uzunluğu <= max_get_reg_bytes (etkin değer: "
            f"{limits.max_get_reg_bytes} byte)",
        ),
    }
    if record.example_id == "INVALID_CRC_ERROR":
        return "Yok; kasıtlı CRC hatası örneği."
    if record.example_id.startswith("INVALID_"):
        return "Yok; kasıtlı geçersiz örnek (CRC doğrudur)."
    return "; ".join(conditions.get(record.example_id, ("Yok",)))


def _frame_field_rows(frame: bytes) -> tuple[tuple[str, str, str], ...]:
    """Split a frame into byte-index, field name and hex rows.

    Implements: SUB-GEN-022

    Args:
        frame: Encoded frame.

    Returns:
        Rows ``(byte index range, field, hex bytes)`` for HEADER .. CRC.
    """
    sizes = PROTOCOL_SPEC["field_sizes"]
    # Fixed field order before the payload (packet_and_command_spec.md); the
    # payload spans from the end of LENGTH to the trailing big-endian CRC.
    leading = ("HEADER", "DIRECTION", "CMD", "REGION", "ALIAS", "OFFSET", "LENGTH")
    crc_start = len(frame) - sizes["CRC"]
    spans: list[tuple[str, int, int]] = []
    cursor = 0
    for name in leading:
        spans.append((name, cursor, cursor + sizes[name]))
        cursor += sizes[name]
    if crc_start > cursor:
        spans.append(("PAYLOAD", cursor, crc_start))
    spans.append(("CRC", crc_start, len(frame)))
    return tuple(
        (
            str(start) if end - start == 1 else f"{start}..{end - 1}",
            name,
            _format_hex_bytes(frame[start:end]),
        )
        for name, start, end in spans
    )


def _format_hex_bytes(data: bytes) -> str:
    """Format bytes as uppercase space separated hex.

    Implements: SUB-GEN-022, XLS-R004

    Args:
        data: Bytes to format.

    Returns:
        Text such as ``41 42 43``.
    """
    return " ".join(f"{byte:02X}" for byte in data)


def _hex_value(value: int, width_bits: int) -> str:
    """Format an unsigned value as canonical hex text.

    Implements: MOD-GEN-010, XLS-R003, DOC-R004

    Args:
        value: Non-negative value.
        width_bits: Width that fixes ``ceil(width_bits / 4)`` uppercase digits.

    Returns:
        Text such as ``0x0100FFFFFFFF0000``.
    """
    # Canonical hex keeps all ceil(width_bits / 4) digits so that 64-bit resets
    # and masks keep their leading zeros and are never rounded by consumers that
    # use IEEE754 doubles (communication_artifact_generator.md, Host JSON semasi;
    # Excel and Word templates: 64-bit values as 16 hex digits).
    digits = max(1, -(-width_bits // 4))
    return f"0x{value:0{digits}X}"


def _vhdl_package_header(model: NormalizedModel, package_name: str) -> str:
    """Build the generated VHDL file header comment.

    Implements: SUB-GEN-016, ICD-R004

    Contains package name, generator version, profile name, protocol version,
    config hash, a do-not-edit note and DEMO_MARK when ``model.demo``.

    Args:
        model: Normalized model.
        package_name: Package name.

    Returns:
        Comment block text ending with a newline.
    """
    version = ".".join(str(part) for part in model.metadata.protocol_version)
    rule = "-- " + "=" * 74
    lines = [
        rule,
        f"-- {package_name}",
        f"-- Generator: communication_artifact_generator.py {model.generator_version}",
        "-- Generated file: do not edit; change USER CONFIG and regenerate.",
        f"-- Profile: {model.metadata.profile_name}",
        f"-- Map revision: {model.metadata.map_revision}",
        f"-- Protocol version: {version}",
        f"-- Config hash: {model.config_hash}",
    ]
    # Every DEMO output carries the non-production mark in its header
    # (source_of_truth_ve_artifact_uretimi.md, Uretim ve bagimlilik sirasi).
    if model.demo:
        lines.append(f"-- {DEMO_MARK}")
    lines.append(rule)
    return "\n".join(lines) + "\n"


def _vhdl_slv_literal(value: int, width_bits: int) -> str:
    """Format a VHDL std_logic_vector literal without 32-bit integer conversion.

    Implements: MOD-GEN-004

    Uses ``x".."`` when ``width_bits`` is a multiple of 4, otherwise a binary
    literal.

    Args:
        value: Non-negative value fitting ``width_bits``.
        width_bits: Literal width.

    Returns:
        VHDL literal text.
    """
    # A hex bit-string literal only fits widths that are a multiple of 4; any
    # other width uses a binary string literal so that the literal has exactly
    # width_bits elements. Python formatting avoids any 32-bit VHDL integer
    # conversion (REG_ADDRESS_MAP_PKG, C_REG_RESET_VALUE).
    if width_bits % 4 == 0:
        return f'x"{value:0{width_bits // 4}X}"'
    return f'"{value:0{width_bits}b}"'


def _selected_office_formats(icd: str) -> tuple[str, ...]:
    """Map an ``--icd`` value to the selected Office formats.

    Implements: MOD-GEN-043

    Args:
        icd: One of ICD_CHOICES.

    Returns:
        Subset of ``("docx", "xlsx")`` in that order; empty for ``none``.
    """
    # --icd both selects both Office files; none disables Office generation and
    # the reopen checks only (generator spec, Determinizm ve yayinlama).
    selection: dict[str, tuple[str, ...]] = {
        "docx": ("docx",),
        "xlsx": ("xlsx",),
        "both": ("docx", "xlsx"),
        "none": (),
    }
    return selection[icd]


def _load_office_module(module_name: str, output_format: str) -> Any:
    """Import an Office serializer dependency on demand.

    Implements: MOD-GEN-021

    Args:
        module_name: Module to import (``docx`` or ``openpyxl``).
        output_format: Format that needs it, used in the error message.

    Returns:
        The imported module.

    Raises:
        EmitterError: If the module cannot be imported; the message names only
            that format.
    """
    try:
        return importlib.import_module(module_name)
    except ImportError as exc:
        raise EmitterError(
            output_format,
            f"{output_format} output needs the {module_name!r} module: {exc}",
        ) from exc


def _cover_date() -> str:
    """Return the Word cover date taken at generation time.

    Implements: MOD-GEN-039

    Returns:
        ISO date text; never part of config_hash or JSON.
    """
    # The cover date is taken at generation time and is kept out of config_hash
    # and JSON (communication_artifact_generator.md, Determinizm ve yayinlama).
    return datetime.date.today().isoformat()


def _write_staged_outputs(
    model: NormalizedModel, content: IcdContent, stage_dir: Path, icd: str
) -> None:
    """Write all selected outputs into the staging directory.

    Implements: SUB-GEN-016, SUB-PKG-006

    Writes the four packages under RTL_DIR_NAME, HOST_JSON_FILE under
    HOST_DIR_NAME and the selected Office files under ICD_DIR_NAME as UTF-8
    text with LF line endings.

    Args:
        model: Normalized model.
        content: ICD content.
        stage_dir: Staging directory.
        icd: Selected ``--icd`` value.

    Raises:
        EmitterError: On IO or dependency failure.
    """
    rtl_dir = stage_dir / RTL_DIR_NAME
    host_dir = stage_dir / HOST_DIR_NAME
    icd_dir = stage_dir / ICD_DIR_NAME
    # One file per generated package; INTERNAL_ADDRESS_MAP_PKG is never emitted
    # (ortak_rtl_package_sozlesmesi.md, Sistem siniri ve bilesenler).
    packages = (
        (COMM_ADDRESS_CONFIG_PKG_FILE, emit_comm_address_config_pkg),
        (MEM_LAYOUT_PKG_FILE, emit_mem_layout_pkg),
        (RAM_ADDRESS_MAP_PKG_FILE, emit_ram_address_map_pkg),
        (REG_ADDRESS_MAP_PKG_FILE, emit_reg_address_map_pkg),
    )
    office_emitters = {"docx": (DOCX_FILE, emit_docx), "xlsx": (XLSX_FILE, emit_xlsx)}
    target = stage_dir
    try:
        for directory in (rtl_dir, host_dir):
            target = directory
            directory.mkdir(parents=True, exist_ok=True)
        for file_name, emitter in packages:
            target = rtl_dir / file_name
            target.write_text(emitter(model), encoding="utf-8", newline="\n")
        target = host_dir / HOST_JSON_FILE
        target.write_text(emit_host_json(model), encoding="utf-8", newline="\n")
        formats = _selected_office_formats(icd)
        if formats:
            target = icd_dir
            icd_dir.mkdir(parents=True, exist_ok=True)
        for output_format in formats:
            office_name, office_emitter = office_emitters[output_format]
            target = icd_dir / office_name
            office_emitter(content, target)
    except OSError as error:
        raise EmitterError(
            str(target), f"cannot write staged output: {error}"
        ) from error


def _check_vhdl_text(
    path: Path, expected_text: str, required_names: tuple[str, ...]
) -> None:
    """Check a reopened generated VHDL package.

    Implements: SUB-GEN-018, SUB-GEN-076

    Checks equality with the expected text, absence of unresolved markers or
    deferred constants, no duplicate declarations and presence of every
    required name. This is not a VHDL compilation.

    Args:
        path: Reopened file.
        expected_text: Text produced by the emitter.
        required_names: Type and constant names that must be declared.

    Raises:
        EmitterError: For any deviation.
    """
    where = str(path)
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            actual = handle.read()
    except (OSError, UnicodeError) as error:
        raise EmitterError(
            where, f"cannot reopen generated package: {error}"
        ) from error
    if actual != expected_text:
        raise EmitterError(where, "reopened package differs from the emitted text")
    # Structural checks run on code only; comments may quote config descriptions.
    code = "\n".join(line.split("--", 1)[0] for line in actual.splitlines())
    marker = re.search(r"\{[A-Za-z_]\w*\}", code)
    if marker is not None:
        raise EmitterError(where, f"unresolved template marker {marker.group(0)}")
    declaration = re.search(r"\bpackage\s+(?!body\b)\w+\s+is\b", code, re.IGNORECASE)
    if declaration is None:
        raise EmitterError(where, "package declaration is missing")
    body = re.search(r"\bpackage\s+body\b", code, re.IGNORECASE)
    end = body.start() if body is not None else len(code)
    declarative_part = code[declaration.end() : end]
    # A constant declaration without ':=' is a deferred (unresolved) constant
    # (communication_artifact_generator.md, Yerel kontroller: VHDL). Parameter
    # fragments of subprogram declarations are skipped by their return clause or
    # unbalanced parentheses.
    for statement in declarative_part.split(";"):
        text = statement.strip()
        if not re.match(r"constant\b", text, re.IGNORECASE) or ":=" in text:
            continue
        has_return = re.search(r"\breturn\b", text, re.IGNORECASE) is not None
        if has_return or text.count("(") != text.count(")"):
            continue
        raise EmitterError(where, f"deferred or unresolved constant: {text}")
    # VHDL identifiers are case-insensitive, so duplicates compare lowercased.
    seen: set[str] = set()
    object_pattern = r"\b(?:constant|type|subtype)\s+(\w+)"
    for name in re.findall(object_pattern, declarative_part, re.IGNORECASE):
        key = name.lower()
        if key in seen:
            raise EmitterError(where, f"duplicate declaration of {name}")
        seen.add(key)
    declaration_pattern = r"\b(?:constant|type|subtype|function|procedure)\s+(\w+)"
    declared = {
        name.lower() for name in re.findall(declaration_pattern, code, re.IGNORECASE)
    }
    missing = [name for name in required_names if name.lower() not in declared]
    if missing:
        raise EmitterError(where, f"missing declarations: {', '.join(missing)}")


def _check_json_output(path: Path, model: NormalizedModel) -> None:
    """Check the reopened host JSON against the model.

    Implements: MOD-GEN-011, MOD-GEN-010, SUB-GEN-069

    Verifies mandatory keys, counts, config hash, service limits,
    max_telemetry_payload_bytes, reset_hex and mask_hex values, empty
    ``fields[]`` for whole-cell registers, null event and status_bit for
    unbound slots and ``host_usage`` via the text checks.

    Args:
        path: Reopened JSON file.
        model: Normalized model.

    Raises:
        EmitterError: For any deviation.
    """
    where = str(path)
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    except (OSError, ValueError) as exc:
        raise EmitterError(where, f"host JSON cannot be reopened: {exc}") from exc
    root_keys = (
        "metadata",
        "protocol",
        "system",
        "service_limits",
        "regions",
        "aliases",
        "ram_blocks",
        "registers",
        "telemetry_descriptor",
        "diagnostics",
        "host_usage",
    )
    if not isinstance(data, dict) or tuple(data) != root_keys:
        raise EmitterError(where, "root keys differ from the Host JSON schema")
    # All numeric values must be integers; a float would lose 64-bit precision
    # (communication_artifact_generator.md, Host JSON semasi).
    pending: list[Any] = [data]
    while pending:
        item = pending.pop()
        if isinstance(item, float):
            raise EmitterError(where, f"non-integer number {item!r}")
        if isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    problems: list[str] = []
    usage_strings: list[str] = []
    try:
        metadata = data["metadata"]
        if metadata["config_hash"] != model.config_hash:
            problems.append("config_hash differs from the model")
        if metadata["production"] is not model.production:
            problems.append("production flag differs from the model")
        counted = (
            ("regions", model.regions),
            ("aliases", model.aliases),
            ("ram_blocks", model.ram_blocks),
            ("registers", model.cells),
            ("diagnostics", model.diagnostics),
        )
        for key, items in counted:
            if len(data[key]) != len(items):
                problems.append(f"{key} count {len(data[key])} != {len(items)}")
        if problems:
            raise EmitterError(where, "; ".join(problems))
        if data["service_limits"] != asdict(model.service_limits):
            problems.append("service_limits differ from the model")
        payload_limit = model.system.max_telemetry_payload_bytes
        if data["system"]["max_telemetry_payload_bytes"] != payload_limit:
            problems.append("max_telemetry_payload_bytes differs from the model")
        for entry, block in zip(data["ram_blocks"], model.ram_blocks, strict=True):
            # telemetry_source_base equals the COMM byte base (Model olusturma).
            if entry["telemetry_source_base"] != block.base:
                problems.append(f"{block.region_name}/{block.alias_name}: source base")
        for entry, cell in zip(data["registers"], model.cells, strict=True):
            if entry["reset_hex"] != _hex_value(cell.reset, cell.width_bits):
                problems.append(f"{cell.name}: reset_hex differs from the model")
            # A whole-cell register keeps an empty fields[] (Field modeli).
            if not cell.fields and entry["fields"]:
                problems.append(f"{cell.name}: whole-cell register has fields")
            expected_masks = [_hex_value(f.mask, cell.width_bits) for f in cell.fields]
            if [field["mask_hex"] for field in entry["fields"]] != expected_masks:
                problems.append(
                    f"{cell.name}: fields or mask_hex differ from the model"
                )
        for entry, slot in zip(data["diagnostics"], model.diagnostics, strict=True):
            if "event" not in entry or "status_bit" not in entry:
                problems.append(f"{slot.name}: event or status_bit key is missing")
                continue
            bound = (entry["event"], entry["status_bit"])
            if bound != (slot.event, slot.status_bit):
                problems.append(f"{slot.name}: binding differs from the model")
        pending = [data["host_usage"]]
        while pending:
            item = pending.pop()
            if isinstance(item, str):
                usage_strings.append(item)
            elif isinstance(item, dict):
                pending.extend(item.values())
            elif isinstance(item, list):
                pending.extend(item)
    except (KeyError, TypeError) as exc:
        raise EmitterError(where, f"host JSON structure deviates: {exc!r}") from exc
    if problems:
        raise EmitterError(where, "; ".join(problems))
    usage_where = f"{where}.host_usage"
    usage_text = "\n".join(usage_strings)
    _check_usage_texts(usage_text, usage_where)
    _check_reset_texts(usage_text, model, usage_where)
    _check_telemetry_texts(usage_text, model, usage_where)
    _check_uncertain_texts(usage_text, usage_where)
    # Content/model equality: the reopened text must equal a fresh emission of the
    # same normalized model (Yerel kontroller ve kabul olcutleri).
    if text != emit_host_json(model):
        raise EmitterError(where, "host JSON content differs from the normalized model")


def _check_examples(
    model: NormalizedModel, examples: tuple[ExampleRecord, ...]
) -> None:
    """Check example frames independently of the builder.

    Implements: SUB-GEN-022, MOD-GEN-027, MOD-GEN-023

    The CRC check vector of PROTOCOL_SPEC must match both CRC functions; every
    frame of a non-negative example must have a valid header, length and a
    CRC recomputed with ``_crc16_reference_bitwise``; not-applicable records
    must carry no request or response; applicability must match the model.

    Args:
        model: Normalized model.
        examples: Example records.

    Raises:
        EmitterError: For any deviation.
    """
    crc_spec = PROTOCOL_SPEC["crc"]
    expected_check = crc_spec["check_value"]
    # Independent CRC evidence: the table-driven builder CRC and the bitwise
    # reference must both meet the standard check vector (Paket, CRC ve ornek
    # yardimcilari: ASCII 123456789 -> 29B1).
    table_check = crc16_ccitt_false(crc_spec["check_input"])
    reference_check = _crc16_reference_bitwise(crc_spec["check_input"])
    if table_check != expected_check or reference_check != expected_check:
        raise EmitterError(
            "PROTOCOL_SPEC.crc.check_value",
            f"CRC check vector mismatch: table 0x{table_check:04X}, reference "
            f"0x{reference_check:04X}, expected 0x{expected_check:04X}",
        )
    sizes = PROTOCOL_SPEC["field_sizes"]
    commands = PROTOCOL_SPEC["commands"]
    to_fpga = PROTOCOL_SPEC["directions"]["HOST_TO_FPGA"]
    to_host = PROTOCOL_SPEC["directions"]["FPGA_TO_HOST"]
    header = bytes(PROTOCOL_SPEC["header"])
    overhead = PROTOCOL_SPEC["frame_overhead_bytes"]
    crc_size = sizes["CRC"]
    # Byte positions follow the fixed frame order HEADER, DIRECTION, CMD, REGION,
    # ALIAS, OFFSET, LENGTH (packet_and_command_spec.md).
    direction_pos = sizes["HEADER"]
    cmd_pos = direction_pos + sizes["DIRECTION"]
    length_pos = cmd_pos + sizes["CMD"] + sizes["REGION"] + sizes["ALIAS"]
    length_pos += sizes["OFFSET"]
    limits = model.service_limits
    limit_values = {
        **asdict(limits),
        "max_telemetry_payload_bytes": model.system.max_telemetry_payload_bytes,
    }
    # LENGTH of every legal frame is bounded by the ceiling of its service.
    length_limits = {
        (to_fpga, commands["SET_RAM"]): limits.max_set_ram_bytes,
        (to_fpga, commands["GET_RAM"]): limits.max_get_ram_bytes,
        (to_fpga, commands["SET_REG"]): limits.max_set_reg_bytes,
        (to_fpga, commands["GET_REG"]): limits.max_get_reg_bytes,
        (to_host, commands["GET_RAM"]): limits.max_get_ram_bytes,
        (to_host, commands["GET_REG"]): limits.max_get_reg_bytes,
        (to_host, commands["TELEMETRY"]): limit_values["max_telemetry_payload_bytes"],
    }
    get_requests = (commands["GET_RAM"], commands["GET_REG"])
    ram_commands = (commands["SET_RAM"], commands["GET_RAM"])
    # Applicability and LENGTH of the limit examples follow the model: both need
    # max_get_ram_bytes >= 8; the maximum is the largest word multiple within the
    # GET_RAM ceiling and the largest alias.
    limit_applicable = limits.max_get_ram_bytes >= EXAMPLE_MIN_RAM_BYTES
    largest_alias = max(alias.size_bytes for alias in model.aliases)
    usable = min(limits.max_get_ram_bytes, largest_alias)
    expected_lengths = {
        "GET_RAM_MIN_LENGTH": RAM_WORD_BYTES,
        "GET_RAM_MAX_LENGTH": usable - usable % RAM_WORD_BYTES,
    }
    seen_ids: set[str] = set()
    for example in examples:
        path = f"examples.{example.example_id}"
        if example.example_id in seen_ids:
            raise EmitterError(path, "duplicate example_id")
        seen_ids.add(example.example_id)
        candidates = (("request", example.request), ("response", example.response))
        frames = [(label, frame) for label, frame in candidates if frame is not None]
        info = example.not_applicable
        is_limit = example.example_id in expected_lengths
        if is_limit and (info is None) != limit_applicable:
            raise EmitterError(path, "applicability differs from max_get_ram_bytes")
        if info is not None:
            # GET request and response hex are suppressed together.
            if frames:
                raise EmitterError(path, "not-applicable record carries frame hex")
            # A record naming a ceiling must carry the model value and the model
            # value must really be below the required minimum.
            model_value = limit_values.get(info.condition_name)
            if model_value is not None:
                required = re.match(r"\s*(\d+)", info.required_value)
                if str(model_value) not in info.effective_value:
                    raise EmitterError(path, "effective value differs from the model")
                if required is not None and model_value >= int(required.group(1)):
                    raise EmitterError(path, "ceiling meets the requirement")
            continue
        if example.negative and example.response is not None:
            raise EmitterError(path, "invalid example must expect no response")
        for label, frame in frames:
            frame_path = f"{path}.{label}"
            if len(frame) < overhead or frame[: len(header)] != header:
                raise EmitterError(
                    frame_path, "missing header or frame shorter than overhead"
                )
            stored_crc = int.from_bytes(frame[-crc_size:], "big")
            covered = frame[direction_pos:-crc_size]
            crc_ok = stored_crc == _crc16_reference_bitwise(covered)
            # Only the separate CRC error example may carry a wrong CRC; semantic
            # negatives keep a correct CRC.
            if example.example_id == "INVALID_CRC_ERROR":
                if crc_ok:
                    raise EmitterError(frame_path, "CRC error example has a valid CRC")
                continue
            if not crc_ok:
                raise EmitterError(frame_path, "CRC differs from the reference CRC")
            if example.negative:
                continue
            direction = frame[direction_pos]
            cmd = frame[cmd_pos]
            length_bytes = frame[length_pos : length_pos + sizes["LENGTH"]]
            length = int.from_bytes(length_bytes, "big")
            ceiling = length_limits.get((direction, cmd))
            if ceiling is None:
                raise EmitterError(frame_path, "unsupported DIRECTION and CMD pair")
            # GET requests carry no payload; every other frame has LENGTH bytes.
            is_get_request = direction == to_fpga and cmd in get_requests
            expected_payload = 0 if is_get_request else length
            if length <= 0 or len(frame) - overhead != expected_payload:
                raise EmitterError(
                    frame_path, f"LENGTH {length} does not match the payload"
                )
            if length > ceiling:
                raise EmitterError(
                    frame_path, f"LENGTH {length} exceeds service ceiling {ceiling}"
                )
            if cmd in ram_commands and length % RAM_WORD_BYTES != 0:
                raise EmitterError(frame_path, "RAM LENGTH is not a multiple of 8")
            if is_limit and length != expected_lengths[example.example_id]:
                raise EmitterError(frame_path, "limit example LENGTH differs")


def _check_usage_texts(text: str, where: str) -> None:
    """Check the no-burst rules and the GET_REG guarantee note in a text.

    Implements: MOD-GEN-016

    All NO_BURST_RULES and GET_REG_GUARANTEE_NOTE must be present and no
    FORBIDDEN_USAGE_PHRASES entry may appear.

    Args:
        text: Usage text of one output location.
        where: Output location for the error path.

    Raises:
        EmitterError: If content is missing or forbidden text is found.
    """
    normalized = _normalize_text(text)
    # The three mandatory no-burst rules and the separate GET_REG guarantee note
    # must all be present (communication_artifact_generator.md, ICD uretimi).
    missing = [
        rule
        for rule in (*NO_BURST_RULES, GET_REG_GUARANTEE_NOTE)
        if _normalize_text(rule) not in normalized
    ]
    if missing:
        raise EmitterError(where, f"missing usage text: {missing[0]}")
    # Text forbidding GET_REG in WINDOWED, calling it a profile violation, adding
    # a fourth mandatory rule or promising an unconditional target is rejected.
    folded = normalized.casefold()
    for phrase in FORBIDDEN_USAGE_PHRASES:
        if phrase.casefold() in folded:
            raise EmitterError(where, f"forbidden usage text found: {phrase}")


def _check_reset_texts(text: str, model: NormalizedModel, where: str) -> None:
    """Check the common reset start text bound to the model resets.

    Implements: MOD-GEN-017

    Searches ``_normalize_text(_reset_start_text(model))`` in
    ``_normalize_text(text)``.

    Args:
        text: Text of one output location.
        model: Normalized model.
        where: Output location for the error path.

    Raises:
        EmitterError: If the filled RESET_START_TEMPLATE is missing.
    """
    # MOD-GEN-017: the reset start sentence is filled from the normalized model
    # resets, so a match proves that the text is bound to the published model
    # values (communication_artifact_generator.md, ICD uretimi, Ortak reset
    # baslangici).
    expected = _normalize_text(_reset_start_text(model))
    if expected not in _normalize_text(text):
        raise EmitterError(
            where, "common reset start text bound to the model resets is missing"
        )


def _check_telemetry_texts(text: str, model: NormalizedModel, where: str) -> None:
    """Check the descriptor setup prerequisites and telemetry reopen text.

    Implements: MOD-GEN-019, SYS-CRC-009

    Searches ``_descriptor_setup_text(model)`` and TELEMETRY_REOPEN_TEXT, both
    passed through ``_normalize_text``, in ``_normalize_text(text)``.

    Args:
        text: Text of one output location.
        model: Normalized model.
        where: Output location for the error path.

    Raises:
        EmitterError: If the filled DESCRIPTOR_SETUP_TEMPLATE or
            TELEMETRY_REOPEN_TEXT is missing.
    """
    normalized = _normalize_text(text)
    # MOD-GEN-019, SYS-CRC-009: both REG capacity prerequisites and the layout
    # prerequisite are bound from the model; the reopen rules are fixed wording
    # (communication_artifact_generator.md, ICD uretimi, 64-byte descriptor
    # kurulumu ve tam active readback).
    required_texts = (
        ("descriptor setup prerequisite text", _descriptor_setup_text(model)),
        ("telemetry reopen text", TELEMETRY_REOPEN_TEXT),
    )
    for label, expected in required_texts:
        if _normalize_text(expected) not in normalized:
            raise EmitterError(where, f"{label} is missing")


def _check_uncertain_texts(text: str, where: str) -> None:
    """Check the UNCERTAIN recovery text.

    Implements: MOD-GEN-020

    Args:
        text: Text of one output location.
        where: Output location for the error path.

    Raises:
        EmitterError: If any UNCERTAIN_RECOVERY_TEXTS entry is missing.
    """
    normalized = _normalize_text(text)
    # MOD-GEN-020: every sentence of the shared template must be given as explicit
    # text; a link alone is not enough (communication_artifact_generator.md, ICD
    # uretimi, GET_RAM duplicate reddi ve UNCERTAIN toparlanma siniri).
    for index, expected in enumerate(UNCERTAIN_RECOVERY_TEXTS):
        if _normalize_text(expected) not in normalized:
            raise EmitterError(
                where, f"UNCERTAIN recovery text {index} is missing: {expected}"
            )


def _check_example_texts(
    text: str, examples: tuple[ExampleRecord, ...], where: str
) -> None:
    """Check example publication in a reopened Office text.

    Implements: MOD-GEN-027, SYS-CRC-009, SUB-GEN-022

    Both the text and the expected strings pass through ``_normalize_text``.
    Hex is compared as the sequence of byte tokens of ``_format_hex_bytes``:
    a frame counts as present if its full token sequence occurs in the
    normalized text (16-byte line splits collapse to single spaces). For a
    not-applicable record ``_format_not_applicable(info)`` must be present and
    the token sequence of neither frame of the example may appear.

    Args:
        text: Text of one Office output.
        examples: Example records.
        where: Output location for the error path.

    Raises:
        EmitterError: For wrong hex, missing record or inconsistent content.
    """
    # Hex is matched as a whole sequence of byte tokens on token boundaries, so
    # the 16-byte line splits of the Office emitters collapse to single spaces
    # (generator spec, Orneklerin yayin icerigi; crc_and_examples_spec.md).
    normalized = f" {_normalize_text(text)} "
    for example in examples:
        frames = [
            frame for frame in (example.request, example.response) if frame is not None
        ]
        if example.not_applicable is not None:
            record = _normalize_text(_format_not_applicable(example.not_applicable))
            if record not in normalized:
                raise EmitterError(
                    where,
                    f"{example.example_id}: not-applicable record missing",
                )
            # A not-applicable example publishes neither request nor response hex.
            if frames:
                raise EmitterError(
                    where,
                    f"{example.example_id}: not-applicable example carries a frame",
                )
            continue
        for frame in frames:
            tokens = _normalize_text(_format_hex_bytes(frame))
            if f" {tokens} " not in normalized:
                raise EmitterError(
                    where,
                    f"{example.example_id}: frame hex {tokens[:23]} missing",
                )


def _reset_start_text(model: NormalizedModel) -> str:
    """Fill RESET_START_TEMPLATE from the model resets.

    Implements: MOD-GEN-017

    ``mode_reset_hex`` is ``_hex_value`` of the MODE role cell reset with its
    width_bits; ``descriptor_reset_hex`` is ``_hex_value`` of the descriptor
    slot 0 reset with its width_bits. Shared by emitters and checks.

    Args:
        model: Normalized model.

    Returns:
        Filled reset start text.
    """
    # MOD-GEN-017: the reset values come only from the validated model; the
    # template never carries a second reset literal. Cells are sorted by address,
    # so the first MODE role cell and descriptor member 0 are deterministic; the
    # validated model contains both (single DESCRIPTOR group, MODE role cell).
    mode_cell = next(cell for cell in model.cells if cell.role == "MODE")
    descriptor_cell = next(
        cell
        for cell in model.cells
        if cell.role == "DESCRIPTOR" and cell.member_index == 0
    )
    return RESET_START_TEMPLATE.format(
        mode_reset_hex=_hex_value(mode_cell.reset, mode_cell.width_bits),
        descriptor_reset_hex=_hex_value(
            descriptor_cell.reset, descriptor_cell.width_bits
        ),
    )


def _descriptor_setup_text(model: NormalizedModel) -> str:
    """Fill DESCRIPTOR_SETUP_TEMPLATE from the model.

    Implements: MOD-GEN-019, SYS-CRC-009

    ``base_hex`` is ``_hex_value(base, 16)``; ``stride`` and ``size_bytes`` are
    decimal; ``layout_state`` is LAYOUT_STATE_OK when
    ``descriptor_layout.hole_free_64`` else LAYOUT_STATE_FAIL. Shared by
    emitters and checks.

    Args:
        model: Normalized model.

    Returns:
        Filled descriptor setup text.
    """
    layout = model.descriptor_layout
    limits = model.service_limits
    # SYS-CRC-009: the layout prerequisite is computed from the same normalized
    # model as the two REG capacity prerequisites (crc_and_examples_spec.md, Tam
    # hex uygulanabilirlik kosullari).
    layout_state = LAYOUT_STATE_OK if layout.hole_free_64 else LAYOUT_STATE_FAIL
    return DESCRIPTOR_SETUP_TEMPLATE.format(
        max_set_reg_bytes=limits.max_set_reg_bytes,
        max_get_reg_bytes=limits.max_get_reg_bytes,
        base_hex=_hex_value(layout.base, 16),
        stride=layout.stride,
        size_bytes=layout.size_bytes,
        layout_state=layout_state,
    )


def _format_not_applicable(info: NotApplicableInfo) -> str:
    """Render a not-applicable record with NOT_APPLICABLE_FORMAT.

    Implements: MOD-GEN-027

    Shared by the ICD content builder and ``_check_example_texts``.

    Args:
        info: Not-applicable record.

    Returns:
        Text starting with NOT_APPLICABLE_TEXT.
    """
    return NOT_APPLICABLE_FORMAT.format(
        text=NOT_APPLICABLE_TEXT,
        operation=info.operation,
        condition_name=info.condition_name,
        required_value=info.required_value,
        effective_value=info.effective_value,
    )


def _normalize_text(text: str) -> str:
    """Collapse every whitespace run to one space and strip the ends.

    Implements: MOD-GEN-021, SUB-GEN-022

    Args:
        text: Raw text.

    Returns:
        Normalized text used by every content check.
    """
    # str.split() without arguments splits on every Unicode whitespace run, so
    # line breaks, tabs and Office cell separators all collapse to one space.
    return " ".join(text.split())


def _read_docx_sections(path: Path) -> dict[str, str]:
    """Reopen a DOCX and collect the text of each Heading 1 section.

    Implements: MOD-GEN-021

    Paragraph and table cell texts are joined with newline characters in
    document order; normalization is done by the checks via
    ``_normalize_text``.

    Args:
        path: DOCX file.

    Returns:
        Section title to concatenated paragraph and table text.

    Raises:
        EmitterError: If the file cannot be opened.
    """
    docx_module = _load_office_module("docx", "docx")
    # python-docx exposes paragraphs and tables only as separate lists; walking the
    # body XML children keeps the document order needed to assign every paragraph
    # and table to the Heading 1 section it belongs to (MOD-GEN-021).
    paragraph_class = importlib.import_module("docx.text.paragraph").Paragraph
    table_class = importlib.import_module("docx.table").Table
    try:
        document = docx_module.Document(str(path))
    except Exception as exc:
        raise EmitterError(str(path), f"DOCX cannot be reopened: {exc}") from exc
    sections: dict[str, list[str]] = {}
    # Cover and table of contents text before the first Heading 1 belongs to no
    # section.
    current: list[str] | None = None
    for element in document.element.body.iterchildren():
        # lxml comments and processing instructions have a non-string tag.
        if not isinstance(element.tag, str):
            continue
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = paragraph_class(element, document)
            style_name = paragraph.style.name if paragraph.style is not None else ""
            if style_name == "Heading 1":
                current = sections.setdefault(paragraph.text.strip(), [])
            elif current is not None:
                current.append(paragraph.text)
        elif tag == "tbl" and current is not None:
            table = table_class(element, document)
            for row in table.rows:
                current.extend(cell.text for cell in row.cells)
    return {title: "\n".join(texts) for title, texts in sections.items()}


def _read_xlsx_sheets(path: Path) -> dict[str, str]:
    """Reopen an XLSX and collect the text of each sheet.

    Implements: MOD-GEN-021, XLS-R005

    Non-empty cell values are joined row by row with newline characters;
    normalization is done by the checks via ``_normalize_text``.

    Args:
        path: XLSX file.

    Returns:
        Sheet name to concatenated cell text.

    Raises:
        EmitterError: If the file cannot be opened or has external links.
    """
    openpyxl_module = _load_office_module("openpyxl", "xlsx")
    # The standard library zipfile module is loaded through importlib because the
    # fixed skeleton does not import it; it lists the package parts so that linked
    # external workbooks (xl/externalLinks/) are detected (XLS-R005).
    zipfile_module = importlib.import_module("zipfile")
    try:
        with zipfile_module.ZipFile(path) as archive:
            part_names = archive.namelist()
        workbook = openpyxl_module.load_workbook(str(path))
    except Exception as exc:
        raise EmitterError(str(path), f"XLSX cannot be reopened: {exc}") from exc
    external_parts = [
        name for name in part_names if name.startswith("xl/externalLinks/")
    ]
    if external_parts:
        raise EmitterError(
            str(path),
            "workbook links external workbooks: " + ", ".join(external_parts),
        )
    sheets: dict[str, str] = {}
    for worksheet in workbook.worksheets:
        values = [
            str(value)
            for row in worksheet.iter_rows(values_only=True)
            for value in row
            if value is not None and str(value) != ""
        ]
        sheets[worksheet.title] = "\n".join(values)
    return sheets


def _check_office_structure(
    sections: Mapping[str, str],
    required: tuple[str, ...],
    model: NormalizedModel,
    examples: tuple[ExampleRecord, ...],
    where: str,
) -> None:
    """Check required sections or sheets and their content of one Office file.

    Implements: MOD-GEN-021, XLS-R001, SUB-GEN-018

    Every required key must exist (sheet names under 31 characters, unique);
    usage, reset, telemetry, UNCERTAIN (DOCX timeout section, XLSX KULLANIM
    sheet) and example text checks run on the relevant parts; the four
    service maxima and max_telemetry_payload_bytes must equal the model.

    Args:
        sections: Section or sheet texts.
        required: WORD_SECTION_TITLES or EXCEL_SHEET_NAMES.
        model: Normalized model.
        examples: Example records.
        where: Output file for the error path.

    Raises:
        EmitterError: For a missing section or content deviation.
    """
    # EXCEL_SHEET_NAMES selects the XLSX rules; every other list is the Word one.
    is_xlsx = tuple(required) == EXCEL_SHEET_NAMES
    missing = [key for key in required if key not in sections]
    if missing:
        raise EmitterError(
            where, "missing required sections or sheets: " + ", ".join(missing)
        )
    if is_xlsx:
        # XLS-R001: sheet names are shorter than 31 characters and unique; Excel
        # compares sheet names case-insensitively (excel_icd_template_spec.md,
        # Belge, bolum ve sheet duzeni).
        max_sheet_name_length = 31
        seen_names: set[str] = set()
        for name in sections:
            if len(name) >= max_sheet_name_length:
                raise EmitterError(
                    where, f"sheet name has 31 or more characters: {name}"
                )
            folded = name.casefold()
            if folded in seen_names:
                raise EmitterError(where, f"duplicate sheet name: {name}")
            seen_names.add(folded)
        usage_key = "KULLANIM"
        reset_keys = ("REGISTER", usage_key)
        telemetry_keys = ("TELEMETRY",)
    else:
        # Word places usage, traffic and UNCERTAIN recovery in the timeout section,
        # the register catalogue in section index 5 and the telemetry profile
        # setup in section index 6 of WORD_SECTION_TITLES.
        usage_key = WORD_SECTION_TITLES[WORD_TIMEOUT_SECTION_INDEX]
        reset_keys = (WORD_SECTION_TITLES[5], usage_key)
        telemetry_keys = (WORD_SECTION_TITLES[6],)
    # Usage, reset start, descriptor setup and UNCERTAIN texts are checked in the
    # usage and catalogue locations required by the shared templates
    # (communication_artifact_generator.md, ICD uretimi; Yerel kontroller).
    usage_where = f"{where}[{usage_key}]"
    _check_usage_texts(sections[usage_key], usage_where)
    _check_uncertain_texts(sections[usage_key], usage_where)
    for key in reset_keys:
        _check_reset_texts(sections[key], model, f"{where}[{key}]")
    for key in telemetry_keys:
        _check_telemetry_texts(sections[key], model, f"{where}[{key}]")
    # Examples appear in several sections (for example the start section), so
    # their publication is checked over the whole file text.
    whole_text = "\n".join(sections.values())
    _check_example_texts(whole_text, examples, where)
    # The four service maxima and max_telemetry_payload_bytes must be published
    # with their model values: within one section the value must follow the name
    # as a standalone number (Yerel kontroller, Kapasiteler ve telemetry
    # proseduru).
    limits = model.service_limits
    expected_values = (
        ("max_set_ram_bytes", limits.max_set_ram_bytes),
        ("max_get_ram_bytes", limits.max_get_ram_bytes),
        ("max_set_reg_bytes", limits.max_set_reg_bytes),
        ("max_get_reg_bytes", limits.max_get_reg_bytes),
        ("max_telemetry_payload_bytes", model.system.max_telemetry_payload_bytes),
    )
    normalized_sections = tuple(_normalize_text(text) for text in sections.values())
    for name, value in expected_values:
        value_pattern = re.compile(rf"(?<!\w){value}(?!\w)")
        found = False
        for section_text in normalized_sections:
            position = section_text.find(name)
            if position < 0:
                continue
            if value_pattern.search(section_text, position + len(name)):
                found = True
                break
        if not found:
            raise EmitterError(where, f"{name} with model value {value} is missing")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the generator command line.

    Implements: SUB-GEN-016

    Args:
        argv: Arguments without the program name; None uses ``sys.argv[1:]``.

    Returns:
        Process exit code.
    """
    return run(parse_arguments(argv))


if __name__ == "__main__":
    sys.exit(main())
