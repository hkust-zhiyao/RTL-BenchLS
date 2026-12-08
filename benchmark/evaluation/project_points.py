#!/usr/bin/env python3
"""Stage or score the versioned additional formal project-generation points."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import artifacts
import simulation_suites


ROOT = Path(__file__).resolve().parents[2]
INDEX = 'benchmark/evaluation/project-generation/points.jsonl'
FIXED_INDEX = 'benchmark/evaluation/project-generation/fixed-formal-points.jsonl'
ARP_TX_POINT = 'shared-00001/formal/arp_eth_tx'
ARP_TX_CASES = {'1.2': '1.2-00001', '1.4': '1.4-00008'}
ARP_TX_TOP = 'verify_arp_profile'
ARP_TX_WIDTHS = {
    8: (127, 352, 'fd095aefdd1cf067856faa891acb9721e32135de52027e7dedab501f404f530b'),
    64: (190, 477, '1ac75b02d89d9afaa23ff1768321712a68d8b3fc09c79edfac401f0ec35f9302'),
}
I2C_SLAVE_POINTS = {
    'shared-00012/formal/i2c_slave': {'1.2': '1.2-00012', '1.4': '1.4-00012'},
    'shared-00013/formal/i2c_slave': {'1.2': '1.2-00013', '1.4': '1.4-00013'},
}
I2C_SLAVE_FILTERS = (2, 4)
I2C_SLAVE_TOP = 'i2c_slave_active_filter'
SDRC_REQUEST_POINT = 'shared-00044/formal/sdrc_req_gen'
SDRC_REQUEST_PARAMETERS = {'SDR_DW': 32, 'SDR_BW': 4}
PIT_PRESCALE_DEFAULT_PARAMETERS = {'COUNT_SIZE': 15, 'DECADE_CNTR': 1, 'NO_PRESCALE': 0}
PIT_DEFAULT_PACKAGE = '410ef03a460ab97ddc88fcb4af9e008e3f031e34f248b87628f2caf79459dcde'
PIT_CONFIGURED_DEFAULT = '76d2af93766aca1a99d21dc79e68e63976c5d10f1a4c277cd56be2ea27607cf4'
PCIE_DMA_READ_POINT = 'shared-00009/formal/dma_if_axi_rd'
PCIE_DMA_READ_CASES = {'1.2': '1.2-00009', '1.4': '1.4-00014'}
MULTIPLIER_PATH = 'core/riscv/riscv_multiplier.v'
MULTIPLIER_HEADER = 'core/riscv/riscv_defs.v'
DIVIDER_PATH = 'core/riscv/riscv_divider.v'
ULTRAEMBEDDED_PROJECTS = {'1.2': {'1.2-00027'}, '1.4': {'1.4-00024', '1.4-00025'}}
TURBO8051_ARITHMETIC = {
    'roundtrip-00037/formal/oc8051_multiply',
    'roundtrip-00037/formal/oc8051_divide',
}
TURBO8051_CONTROL_POINTS = {'roundtrip-00037/formal/' + module
                             for module in ('oc8051_alu', 'oc8051_decoder', 'oc8051_tc', 'oc8051_uart', 'oc8051_int')}
EARLY_MIPS_PERIPHERALS = {
    'roundtrip-00047/formal/uart_mmio',
    'roundtrip-00048/formal/uart_mmio',
    'roundtrip-00049/formal/uart_mmio',
    'roundtrip-00049/formal/irq_controller',
    'roundtrip-00049/formal/timer_mmio',
    'roundtrip-00050/formal/uart_mmio',
    'roundtrip-00050/formal/irq_controller',
    'roundtrip-00050/formal/timer_mmio',
}
VHDL_FPU_MODULES = {'pre_norm_addsub', 'post_norm_addsub', 'pre_norm_mul', 'post_norm_mul', 'serial_div', 'sqrt'}
VHDL_FPU_POINTS = {'roundtrip-00032/formal/' + module for module in VHDL_FPU_MODULES}
VEER_EH1_ARITHMETIC_POINTS = {'shared-00016/formal/' + module for module in ('exu_alu_ctl', 'exu_mul_ctl')}
VGA_COMPONENT_POINTS = {'shared-00050/formal/' + module
                        for module in ('vga_pgen', 'vga_tgen', 'vga_wb_master', 'vga_wb_slave')}
FTDI_ASYNC_FIFO_POINT = 'shared-00028/formal/fifo_async'
UART_RX_POINT = 'shared-00029/formal/uart_rx'
UART_TX_POINT = 'shared-00029/formal/uart_tx'
UART_PARENT_POINT = 'shared-00029/formal/uart2axi4'
SPI_CONTROLLER_POINT = 'shared-00049/formal/spi_ctl'
MC_TIMING_POINT = 'shared-00040/formal/mc_timing'
UART_SOURCE_SEPARATOR = b'\n// RTLBenchLS UART source boundary\n'
TIMED_AES_POINTS = {'shared-00032/formal/aes_key_expand_128', 'roundtrip-00029/formal/aes_key_expand_128'}
TIMED_AES_SEPARATOR = b'\n// RTLBenchLS timed AES source boundary\n'
SDRC_BANK_POINT = 'shared-00044/formal/sdrc_bank_ctl'
SDRC_BANK_SEPARATOR = b'\n// RTLBenchLS SDRAM bank source boundary\n'
I2C_TO_WB_INTERFACE_POINT = 'roundtrip-00033/formal/i2c_to_wb_if'
PIT_CONTROL_POINTS = {'shared-00041/formal/pit_regs', 'shared-00041/formal/pit_wb_bus'}
AES_COLUMN_POINTS = {'shared-00034/formal/mix_columns', 'shared-00034/formal/inv_mix_columns'}
AES_KEY_SCHEDULE_POINT = 'shared-00034/formal/key_exp'
AES_KEY_SCHEDULE_SEPARATOR = b'\n// RTLBenchLS AES key schedule source boundary\n'
DES_KEY_SHIFT_POINT = 'roundtrip-00022/formal/key_shift'
TIMED_CIPHER_POINTS = {'shared-00032/formal/aes_cipher_top', 'roundtrip-00029/formal/aes_inv_cipher_top'}
TIMED_CIPHER_SEPARATOR = b'\n// RTLBenchLS timed cipher source boundary\n'
TRACE_PROJECT_POINTS = {'shared-00021/formal/cp0', 'roundtrip-00049/formal/cp0', 'roundtrip-00050/formal/cp0',
                       'shared-00020/formal/divider', 'shared-00024/formal/aes_encipher_block',
                        'shared-00024/formal/aes_decipher_block',
                        'shared-00021/formal/ddr_bridge', 'roundtrip-00050/formal/ddr_bridge'}
TRACE_PROJECT_SEPARATOR = b'\n// RTLBenchLS project trace source boundary\n'
CROSSBAR_PROFILE_CHILDREN = {
    'axicb_slv_switch_rd': ('axicb_pipeline', 'axicb_round_robin_core', 'axicb_scfifo',
                            'axicb_scfifo_regfile', 'axicb_slv_ooo'),
    'axicb_slv_switch_wr': ('axicb_pipeline', 'axicb_round_robin_core', 'axicb_scfifo',
                            'axicb_scfifo_ram', 'axicb_scfifo_regfile', 'axicb_slv_ooo'),
    'axicb_round_robin': ('axicb_round_robin_core',),
    'axicb_slv_ooo': ('axicb_pipeline', 'axicb_round_robin_core', 'axicb_scfifo', 'axicb_scfifo_regfile'),
}
CROSSBAR_PROFILE_POINTS = {'shared-00018/formal/' + n for n in CROSSBAR_PROFILE_CHILDREN}
CROSSBAR_PROFILE_SEPARATOR = b'\n// RTLBenchLS AXI crossbar source boundary\n'
VEER_FIRMWARE_MODULES = {
    'dec_decode_ctl', 'dec_timer_ctl', 'dec_tlu_ctl', 'dma_ctrl', 'exu_div_ctl',
    'ifu_aln_ctl', 'ifu_bp_ctl', 'ifu_ifc_ctl', 'lsu_addrcheck', 'lsu_bus_buffer',
    'lsu_bus_intf', 'lsu_dccm_ctl', 'lsu_stbuf',
}
VEER_FIRMWARE_POINTS = {'shared-00016/formal/' + name for name in VEER_FIRMWARE_MODULES}
VEER_FIRMWARE_SEPARATOR = b'\n// RTLBenchLS VeeR project source boundary\n'


def veer_dependencies(module, task):
    children = {'ifu_aln_ctl': ('design/ifu/ifu_compress_ctl.sv',),
                'lsu_bus_intf': ('design/lsu/lsu_bus_buffer.sv',)}.get(module, ())
    types = ('design/include/veer_types.sv',) if task == '1.4' else ()
    return (*children, 'design/lib/beh_lib.sv', *types)


FAST_AES_CHILDREN = {'aes_cipher_top': ('aes_key_expand_128.v', 'aes_rcon.v', 'aes_sbox.v'),
                     'aes_key_expand_128': ('aes_rcon.v', 'aes_sbox.v')}
FAST_AES_PROJECTS = {'1.4-00040', '1.4-00041', '1.4-00042'}
FAST_AES_POINTS = {'roundtrip-' + project.split('-')[1] + '/formal/' + module
                   for project in FAST_AES_PROJECTS for module in FAST_AES_CHILDREN}
FAST_AES_SEPARATOR = b'\n// RTLBenchLS Fast AES source boundary\n'
DES_TOP_CHILDREN = {'des': ('round.v', 'sboxes.v'), 'passwd_crypt': ('des.v', 'round.v', 'sboxes.v')}
DES_TOP_POINTS = {'roundtrip-00022/formal/' + module for module in DES_TOP_CHILDREN}
DES_TOP_SEPARATOR = b'\n// RTLBenchLS DES project source boundary\n'
DES_ROUND_POINT = 'roundtrip-00022/formal/round'
DES_ROUND_SEPARATOR = b'\n// RTLBenchLS DES round source boundary\n'
ULTRAEMBEDDED_CACHE_MODULES = ('dcache_axi', 'dcache_core', 'icache')
TINYGPU_ALU_POINT = 'shared-00026/formal/alu'
TINYGPU_CONTROLLER_POINTS = {'shared-00026/formal/dispatch', 'shared-00026/formal/scheduler'}
ULTRAEMBEDDED_CPU_MODULES = {'riscv_fetch', 'riscv_issue', 'riscv_pipe_ctrl', 'riscv_csr_regfile', 'riscv_lsu'}
ULTRAEMBEDDED_CPU_POINTS = {prefix + '/formal/' + module for module in ULTRAEMBEDDED_CPU_MODULES
                            for prefix in ('shared-00027', 'roundtrip-00025')}
ULTRAEMBEDDED_DECODER_POINTS = {'shared-00027/formal/riscv_decoder', 'roundtrip-00025/formal/riscv_decoder'}
ULTRAEMBEDDED_CACHE_POINTS = {f'roundtrip-00025/formal/{name}' for name in ULTRAEMBEDDED_CACHE_MODULES}
ULTRAEMBEDDED_CACHE_SEPARATOR = b'\n// RTLBenchLS UltraEmbedded cache source boundary\n'
EVENSGN_EXECUTE_POINT = 'shared-00019/formal/stage_ex'
EVENSGN_LATCH_POINTS = {'shared-00019/formal/stage_id', 'shared-00019/formal/stage_mem'}
I2C_BIT_CONTROLLER_POINT = 'shared-00037/formal/i2c_master_bit_ctrl'
I2C_BYTE_CONTROLLER_POINT = 'shared-00037/formal/i2c_master_byte_ctrl'
I2C_CONTROLLER_SEPARATOR = b'\n// RTLBenchLS I2C controller source boundary\n'
SHARED_BUS_PROFILE_POINTS = {'shared-00040/formal/mc_wb_if', 'shared-00040/formal/mc_refresh',
                             'shared-00048/formal/uart_parser', 'shared-00049/formal/uart_msg_handler',
                             I2C_BIT_CONTROLLER_POINT}
ADI_DMAC_POINTS = {'shared-00015/formal/' + name for name in (
    'address_generator', 'axi_dmac_resize_src', 'request_generator', 'axi_dmac_response_manager',
    'data_mover', 'src_fifo_inf', 'dest_fifo_inf', 'src_axi_mm', 'dest_axi_mm', 'axi_dmac_reset_manager',
    'request_arb')}
ADI_DMAC_ID_HEADER = 'library/axi_dmac/inc_id.vh'
ADI_DMAC_RESP_HEADER = 'library/axi_dmac/resp.vh'
ADI_DMAC_ARBITER_SOURCES = (
    *(f'library/axi_dmac/{name}.v' for name in (
        'address_generator', 'axi_dmac_burst_memory', 'axi_dmac_ext_sync', 'axi_dmac_framelock',
        'axi_dmac_reset_manager', 'axi_dmac_resize_dest', 'axi_dmac_resize_src', 'axi_dmac_response_manager',
        'axi_dmac_transfer', 'axi_register_slice', 'data_mover', 'dest_axi_mm', 'dest_axi_stream', 'dest_fifo_inf',
        'dmac_2d_transfer', 'dmac_sg', 'request_generator', 'response_generator', 'response_handler',
        'splitter', 'src_axi_mm', 'src_axi_stream', 'src_fifo_inf',
    )),
    'library/common/ad_mem.v',
    'library/common/ad_mem_asym.v',
    'library/util_axis_fifo/util_axis_fifo.v',
    'library/util_axis_fifo/util_axis_fifo_address_generator.v',
    'library/util_cdc/sync_bits.v',
    'library/util_cdc/sync_event.v',
    'library/util_cdc/sync_gray.v',
)
ADI_DMAC_CHILDREN = {
    'library/axi_dmac/src_fifo_inf.v': ('library/axi_dmac/data_mover.v',),
    'library/axi_dmac/dest_fifo_inf.v': ('library/axi_dmac/response_generator.v',),
    'library/axi_dmac/src_axi_mm.v': ('library/axi_dmac/splitter.v', 'library/axi_dmac/address_generator.v'),
    'library/axi_dmac/dest_axi_mm.v': ('library/axi_dmac/address_generator.v', 'library/axi_dmac/response_handler.v'),
    'library/axi_dmac/request_arb.v': ADI_DMAC_ARBITER_SOURCES,
}
ADI_DMAC_RESP_MODULES = {'dest_fifo_inf', 'src_axi_mm', 'dest_axi_mm', 'request_arb'}
ADI_DMAC_RESPONSE_SOURCES = ('library/util_axis_fifo/util_axis_fifo.v', 'library/util_cdc/sync_bits.v')
VHDL_FPU_SEPARATOR = b'\n-- RTLBenchLS VHDL source boundary\n'
ACTIVE_PROFILES = {
    'roundtrip-00015/formal/ad_mux_core': (
        'adi_mux_active_profile', 'state_correspondence_sec', {'CH_W': 16, 'CH_CNT': 8, 'EN_REG': 1}, 9),
    'roundtrip-00039/formal/crc_comb': (
        'verify_crc_active', 'combinational', {'CRC_SIZE': 32, 'MASK': 0xffffffff}, 8),
    'roundtrip-00039/formal/crc_parallel': (
        'verify_crc_active', 'combinational', {'CRC_SIZE': 32, 'FRAME_SIZE': 8}, 1),
    'shared-00015/formal/response_generator': (
        'response_generator_active_profile', 'state_correspondence_sec', {'ID_WIDTH': 4}, 1),
    'shared-00015/formal/response_handler': (
        'response_handler_active_profile', 'state_correspondence_sec', {'ID_WIDTH': 4}, 1),
    'shared-00015/formal/splitter': (
        'splitter_active_profile', 'state_correspondence_sec', {'NUM_M': 3}, 1),
}


def binding_digest(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def parameter_profiles(root, row, proof, binding):
    profiles = proof.get('parameter_profiles', [])
    if not profiles:
        return []
    if proof['point_id'] in I2C_SLAVE_POINTS:
        return i2c_slave_profiles(root, row, profiles, binding)
    expected = binding['active_widths']
    widths = [item['width'] for item in profiles]
    if proof['point_id'] == 'shared-00023/formal/sm_debouncer':
        return debouncer_profiles(root, row, profiles, binding, widths)
    task_is_eligible = row['task_id'] == '1.4' or (
        row['task_id'] == '1.2' and proof['point_id'] == f"shared-00021/formal/{row['module']}"
    )
    if (not task_is_eligible or row['module'] not in ('mux2', 'mux3')
            or any(type(width) is not int or width < 1 for width in widths)
            or widths != expected or widths != sorted(set(widths))):
        raise ValueError('The formal package must cover every active MIPS multiplexer width')
    for profile in profiles:
        package = artifacts.load_package(root, profile['package'])
        wrapper = artifacts.verify_asset(root, profile['wrapper']).read_bytes()
        if (package['top'] != 'verify_active_mux' or package['mode'] != 'combinational'
                or package['contract'].get('project_module') != row['module']
                or package['contract'].get('project_parameters') != {'WIDTH': profile['width']}):
            raise ValueError('The packaged proof differs from the bound project module and WIDTH')
        for role in ('positive', 'negative'):
            control = package['controls'][role]
            for side in ('golden', 'revised'):
                suffix = artifacts.verify_asset(root, control[side]).read_bytes()
                if not suffix.endswith(wrapper):
                    raise ValueError('The submitted and qualified parameter wrappers differ')
        reference = artifacts.verify_asset(root, package['controls']['positive']['golden']).read_bytes()
        if not wrapper or hashlib.sha256(reference.removesuffix(b'\n' + wrapper)).hexdigest() != binding['source_sha256']:
            raise ValueError('The fixed parameter wrapper does not preserve the original project source')
    return profiles


def i2c_slave_profiles(root, row, profiles, binding):
    settings = [{'FILTER_LEN': length} for length in I2C_SLAVE_FILTERS]
    instances = binding['active_instances']
    if (row['module'] != 'i2c_slave' or binding['active_parameters'] != settings
            or len(instances) != len(settings)
            or sorted(instances.values()) != list(I2C_SLAVE_FILTERS)
            or [profile['parameters'] for profile in profiles] != settings):
        raise ValueError('The I2C slave requires both original filter profiles and active instances')
    for profile, length in zip(profiles, I2C_SLAVE_FILTERS, strict=True):
        if profile['id'] != f'filter_{length}':
            raise ValueError('The I2C slave filter profile identity changed')
        package = artifacts.load_package(root, profile['package'])
        contract = package['contract']
        if (package['top'] != I2C_SLAVE_TOP or package['mode'] != 'complete_event_transition_sec'
                or contract['project_module'] != row['module']
                or contract['project_parameters'] != profile['parameters']
                or contract['public_output_bits'] != 25 or contract['reset_assumptions'] != []
                or contract['clock_constraints'] != []):
            raise ValueError('The I2C package changes the original interface or event domain')
        wrapper = artifacts.verify_asset(root, profile['wrapper']).read_bytes()
        if not wrapper or f'.FILTER_LEN({length})'.encode() not in wrapper:
            raise ValueError('The staged I2C wrapper does not select its active filter')
        for control in package['controls'].values():
            golden, revised = (artifacts.verify_asset(root, control[side]).read_bytes()
                               for side in ('golden', 'revised'))
            suffix = b'\n' + wrapper
            if (not golden.endswith(suffix) or not revised.endswith(suffix)
                    or hashlib.sha256(golden.removesuffix(suffix)).hexdigest() != binding['source_sha256']):
                raise ValueError('The I2C profile does not bind the original RTL and wrapper')
    return profiles


def arp_transmitter_profiles(root, row, binding):
    profiles = binding['parameter_profiles']
    widths = tuple(ARP_TX_WIDTHS)
    if ([profile['parameters'] for profile in profiles] != [{'DATA_WIDTH': width} for width in widths]
            or sorted(binding['active_instances'].values()) != [8, 8, 8, 8, 64, 64]):
        raise ValueError('The ARP transmitter requires all six active instances at both data widths')
    for width, profile in zip(widths, profiles, strict=True):
        outputs, state, wrapper_sha256 = ARP_TX_WIDTHS[width]
        package = artifacts.load_package(root, profile['package'])
        contract = package['contract']
        wrapper = artifacts.verify_asset(root, profile['wrapper']).read_bytes()
        if (profile['id'] != f'arp_width_{width}' or profile['wrapper']['sha256'] != wrapper_sha256
                or package['top'] != ARP_TX_TOP or package['mode'] != 'complete_event_transition_sec'
                or contract['project_point'] != ARP_TX_POINT or contract['task_id'] != row['task_id']
                or contract['project_module'] != row['module']
                or contract['project_parameters'] != profile['parameters']
                or contract['public_output_bits'] != outputs or contract['source_state_bits'] != state
                or contract['reset_assumptions'] or contract['clock_constraints']):
            raise ValueError('The ARP transmitter package changes the qualified profile or event scope')
        reference = artifacts.verify_asset(root, row['source_files'][0]).read_bytes()
        for control in package['controls'].values():
            original = artifacts.verify_asset(root, control['golden']).read_bytes()
            submission = artifacts.verify_asset(root, control['revised']).read_bytes()
            if original != reference + b'\n' + wrapper or not submission.endswith(b'\n' + wrapper):
                raise ValueError('The ARP proof must stage the exact project-mode reference and width wrapper')
    return profiles


def arp_transmitter_cross_mode(root, proof):
    direct, roundtrip = (proof['modes'][task] for task in ('1.2', '1.4'))
    if direct['active_instances'] != roundtrip['active_instances']:
        raise ValueError('The ARP project modes must agree on all active instances')
    evidence = proof['cross_mode_equivalence']
    if set(evidence) != {str(width) for width in ARP_TX_WIDTHS}:
        raise ValueError('The ARP project sources require equivalence proofs at both widths')
    sources = {}
    for task, bound in proof['modes'].items():
        identity = {'case_id': bound['case_id'], 'point_id': 'arp_eth_tx'}
        row = project_source_binding(root, task, identity, bound, bound['payload_manifest'],
                                     'arp_eth_tx', bound['source_sha256'])
        sources[task] = artifacts.verify_asset(root, row['source_files'][0]).read_bytes()
    for width, (_, state, wrapper_sha256) in ARP_TX_WIDTHS.items():
        cross_mode = json.loads(artifacts.verify_asset(root, evidence[str(width)]).read_text())
        wrapper = artifacts.verify_asset(root, cross_mode['wrapper']).read_bytes()
        if cross_mode['width'] != width or cross_mode['wrapper']['sha256'] != wrapper_sha256:
            raise ValueError('The ARP cross-mode proof does not bind both frozen project sources')
        inputs = {task: hashlib.sha256(source + b'\n' + wrapper).hexdigest()
                  for task, source in sources.items()}
        local = json.loads(artifacts.verify_asset(root, cross_mode['proof']).read_text())
        if (local['status'] != 'equivalent' or local['startup_checked'] is not True
                or local['source_state_bits'] != state or local['source_known_initial_bits'] != state
                or local['complete_transition_induction_proven'] is not True
                or local['four_state_transition_checks'] != {'outputs_equal': True, 'next_equal': True}
                or local['reset_assumptions'] or local['clock_constraints']
                or (local['golden_rtl_sha256'], local['revised_rtl_sha256'])
                != (inputs['1.2'], inputs['1.4'])):
            raise ValueError('The ARP source transfer must prove original four-state event equivalence')


def debouncer_profiles(root, row, profiles, binding, widths):
    instances = binding['active_instances']
    if (row['module'] != 'sm_debouncer' or row['task_id'] not in ('1.2', '1.4')
            or widths != binding['active_widths'] or widths != [1, 4, 5]
            or sorted(instances.values()) != widths or len(instances) != len(widths)):
        raise ValueError('SchoolMIPS requires the exact one-, four- and five-bit debouncer profiles')
    expected_reference = binding['source_sha256']
    for profile in profiles:
        width = profile['width']
        package = artifacts.load_package(root, profile['package'])
        contract = package['contract']
        if (package['mode'] != 'state_correspondence_sec'
                or (contract['clock'], contract['clock_edge'], contract['reset']) != ('clk', 'rising', 'none')):
            raise ValueError('The SchoolMIPS proof changes the active clock or startup domain')
        if width == 1:
            if (profile['package'] != row['package'] or 'wrapper' in profile or package['top'] != row['module']
                    or contract['parameters'] != 'default'
                    or any(control['golden']['sha256'] != expected_reference for control in package['controls'].values())):
                raise ValueError('The one-bit SchoolMIPS profile must reuse the exact retained package')
            continue
        wrapper = artifacts.verify_asset(root, profile['wrapper']).read_bytes()
        if (not wrapper or package['top'] != 'sm_debouncer_active_profile'
                or contract['project_module'] != row['module'] or contract['project_parameters'] != {'SIZE': width}):
            raise ValueError('The packaged SchoolMIPS proof does not bind the active debouncer width')
        suffix = b'\n' + wrapper
        for control in package['controls'].values():
            golden, revised = (artifacts.verify_asset(root, control[side]).read_bytes()
                               for side in ('golden', 'revised'))
            if (not golden.endswith(suffix) or not revised.endswith(suffix)
                    or hashlib.sha256(golden.removesuffix(suffix)).hexdigest() != expected_reference):
                raise ValueError('The SchoolMIPS fixture must preserve the frozen project source and wrapper')
    return profiles


def active_profile(root, row, proof, binding):
    profile = proof.get('active_profile')
    if profile is None:
        return None
    point = proof['point_id']
    top, mode, parameters, instances = ACTIVE_PROFILES[point]
    if (row['module'] != point.rsplit('/', 1)[-1] or binding['active_parameters'] != parameters
            or len(set(binding['active_instances'])) != instances or proof.get('parameter_profiles')):
        raise ValueError('The registered proof must match every active instance and parameter')
    package = artifacts.load_package(root, profile['package'])
    contract = package['contract']
    if (package['top'] != top or package['mode'] != mode or contract['project_module'] != row['module']
            or contract['project_parameters'] != parameters):
        raise ValueError('The packaged proof has a different active module or parameter scope')
    if mode == 'state_correspondence_sec' and (
            contract['clock'], contract['clock_edge'], contract['reset']) != ('clk', 'rising', 'none'):
        raise ValueError('The active project clock or reset domain differs from the proof')
    wrapper = artifacts.verify_asset(root, profile['wrapper']).read_bytes()
    if not wrapper:
        raise ValueError('The active project parameter wrapper is empty')
    reference_sha = binding['source_sha256']
    if row['module'] != 'ad_mux_core':
        closure = {asset['relative']: asset['sha256'] for asset in row['source_files'] + row['header_files']}
        if contract['project_source_closure'] != closure:
            raise ValueError('The active proof does not bind the frozen RTL and includes')
        reference_sha = contract['project_reference_sha256']
    for kind in ('positive', 'negative'):
        control = package['controls'][kind]
        golden, revised = (artifacts.verify_asset(root, control[side]).read_bytes()
                           for side in ('golden', 'revised'))
        if (not golden.endswith(b'\n' + wrapper) or not revised.endswith(b'\n' + wrapper)
                or hashlib.sha256(golden.removesuffix(b'\n' + wrapper)).hexdigest() != reference_sha):
            raise ValueError('The active fixture omits the original source or fixed wrapper')
    return profile


def frozen_project_payloads(root, tasks=('1.2', '1.4')):
    release = json.loads((root / 'benchmark/release.json').read_text())
    return {(task['task'], row['case_id']): row['payload_manifest']
            for task in release['tasks'] if task['task'] in tasks
            for row in artifacts.read_rows(root / task['path'] / 'cases.jsonl')}


def paired_direct_binding(root, retained, case_id, proof, expected_manifest):
    """Resolve a fixed Direct binding from a source-identical retained Round-trip proof."""
    manifest = artifacts.safe_path(root, expected_manifest)
    if proof['payload_manifest'] != expected_manifest or artifacts.digest(manifest) != proof['payload_sha256']:
        raise ValueError('The paired Direct proof does not bind the frozen payload')
    payload = json.loads(manifest.read_text())
    if (payload['task_id'], payload['case_id']) != ('1.2', case_id):
        raise ValueError('A paired Direct proof has the wrong original task identity')
    entries = {file['name']: file for file in payload['files']}
    ownership = entries['public/output_contract.json']
    if ownership['sha256'] != proof['ownership_sha256']:
        raise ValueError('The paired Direct ownership contract changed')
    contract = json.loads(artifacts.verify_asset(root, ownership).read_text())
    candidate_paths = {item['path'] for item in contract['required_files']}
    for entry in retained['source_files']:
        relative = entry['relative']
        artifacts.safe_path(root, relative)
        frozen = entries['private/reference/' + relative]
        if relative not in candidate_paths or frozen['sha256'] != entry['sha256']:
            raise ValueError('The retained proof requires RTL outside the paired Direct submission')
        artifacts.verify_asset(root, frozen)
    for header in retained['header_files']:
        if not any(entry['sha256'] == header['sha256']
                   and entry['name'].endswith('/' + header['relative']) for entry in entries.values()):
            raise ValueError('A retained header differs from the paired Direct payload')
    return {**retained, 'task_id': '1.2', 'case_id': case_id,
            'payload_manifest': expected_manifest, 'payload_sha256': proof['payload_sha256']}


I2C_MASTER_POINTS = {
    'shared-00010/formal/i2c_master', 'shared-00011/formal/i2c_master', 'roundtrip-00011/formal/i2c_master',
}


def adi_dmac_address_rtl(source, header, response_header=None):
    body = re.sub(rb'(?m)^[ \t]*`include[ \t]+"inc_id\.vh"[ \t]*(?://[^\r\n]*)?$',
                  lambda _: header + b'\n', source)
    if response_header is not None:
        body = re.sub(rb'(?m)^[ \t]*`include[ \t]+"resp\.vh"[ \t]*(?://[^\r\n]*)?$',
                      lambda _: response_header + b'\n', body)
    if re.search(rb'`\s*include\b', body):
        raise ValueError('The AXI DMAC proof requires the exact project include closure')
    return body


def project_source_binding(root, task, binding, proof, expected_manifest, module, source_sha256):
    """Bind a standalone project module to its frozen candidate-owned source."""
    manifest = artifacts.safe_path(root, expected_manifest)
    if proof['payload_manifest'] != expected_manifest or artifacts.digest(manifest) != proof['payload_sha256']:
        raise ValueError('The module proof does not bind the frozen project payload')
    payload = json.loads(manifest.read_text())
    if (payload['task_id'], payload['case_id']) != (task, binding['case_id']):
        raise ValueError('The module proof has the wrong project identity')
    entries = {file['name']: file for file in payload['files']}
    source = proof['candidate_path']
    artifacts.safe_path(root, source)
    if task == '1.2':
        ownership = entries['public/output_contract.json']
        contract = json.loads(artifacts.verify_asset(root, ownership).read_text())
        owned = {item['path'] for item in contract['required_files']}
        reference = entries['private/reference/' + source]
    else:
        ownership = entries['case.json']
        contract = json.loads(artifacts.verify_asset(root, ownership).read_text())
        owned = set(contract['source_closure']) - set(contract.get('private_golden_support_files', []))
        reference = entries.get('payload/source/' + source)
        if reference is None:
            reference = entries['private/reference/' + source]
    if (source not in owned or ownership['sha256'] != proof['ownership_sha256']
            or reference['sha256'] != source_sha256):
        raise ValueError('The qualified module is outside the exact candidate-owned project source')
    artifacts.verify_asset(root, reference)
    row = {'id': binding['point_id'], 'task_id': task, 'case_id': binding['case_id'],
           'payload_manifest': expected_manifest, 'payload_sha256': proof['payload_sha256'],
           'module': module, 'source_files': [{**reference, 'relative': source}],
           'header_files': [], 'project_rtl_path': source, 'scored_points': 1}
    if module in ULTRAEMBEDDED_CPU_MODULES | {'riscv_decoder'} and source == f'core/riscv/{module}.v':
        header_path = 'public/support/riscv_defs.v' if task == '1.2' else 'payload/source/' + MULTIPLIER_HEADER
        header = entries[header_path]
        artifacts.verify_asset(root, header)
        if (MULTIPLIER_HEADER in owned) != (task == '1.4'):
            raise ValueError('The decoder header must follow the original project ownership')
        row['decoder_header'] = {**header, 'relative': MULTIPLIER_HEADER, 'submitted': task == '1.4'}
    if source in (*ADI_DMAC_CHILDREN, 'library/axi_dmac/data_mover.v',
                  'library/axi_dmac/address_generator.v', 'library/axi_dmac/request_generator.v'):
        prefix = 'public/support/' if task == '1.2' else 'payload/source/'
        asset = entries[prefix + ADI_DMAC_ID_HEADER]
        artifacts.verify_asset(root, asset)
        row['adi_dmac_header'] = {**asset, 'relative': ADI_DMAC_ID_HEADER, 'submitted': ADI_DMAC_ID_HEADER in owned}
        if module in ADI_DMAC_RESP_MODULES:
            asset = entries[prefix + ADI_DMAC_RESP_HEADER]
            artifacts.verify_asset(root, asset)
            row['adi_dmac_response_header'] = {**asset, 'relative': ADI_DMAC_RESP_HEADER,
                                               'submitted': ADI_DMAC_RESP_HEADER in owned}
    for child in ADI_DMAC_CHILDREN.get(source, ()):
        if child not in owned:
            raise ValueError('Every active AXI DMAC child must bind its candidate-owned source')
        prefix = 'private/reference/' if task == '1.2' else 'payload/source/'
        asset = entries[prefix + child]
        artifacts.verify_asset(root, asset)
        row['source_files'].append({**asset, 'relative': child})
        row['joined_project_sources'] = True
    dependencies = {
        'library/axi_dmac/axi_dmac_response_manager.v': ADI_DMAC_RESPONSE_SOURCES,
        'library/axi_dmac/axi_dmac_reset_manager.v': ('library/util_cdc/sync_bits.v',),
        'RTL/uart2axi4.v': ('RTL/uart_rx.v', 'RTL/uart_tx.v'),
        'rtl/core/sdrc_bank_ctl.v': ('rtl/core/sdrc_bank_fsm.v',),
        'verilog/rtl/key_exp.v': ('verilog/rtl/sbox.v',),
        'rtl/verilog/i2c_master_byte_ctrl.v': ('rtl/verilog/i2c_master_bit_ctrl.v',),
    }.get(source, ())
    if module == 'aes_decipher_block' and manifest.stem in ('1.2-00024', '1.4-00056'):
        dependencies = (Path(source).with_name('aes_inv_sbox.v').as_posix(),)
        row['project_trace_bundle'] = True
    if module == 'riscv_issue' and manifest.stem in ('1.2-00027', '1.4-00024', '1.4-00025'):
        dependencies = ('core/riscv/riscv_pipe_ctrl.v', 'core/riscv/riscv_regfile.v')
    if module in CROSSBAR_PROFILE_CHILDREN and manifest.stem in ('1.2-00018', '1.4-00038'):
        dependencies = tuple('rtl/' + child + '.sv' for child in CROSSBAR_PROFILE_CHILDREN[module])
        row['crossbar_profile_set'] = True
    if module in VEER_FIRMWARE_MODULES and manifest.stem in ('1.2-00016', '1.4-00017'):
        dependencies = veer_dependencies(module, task)
        row['veer_firmware_bundle'] = True
    if module in FAST_AES_CHILDREN and manifest.stem in FAST_AES_PROJECTS:
        dependencies = tuple(Path(source).with_name(name).as_posix() for name in FAST_AES_CHILDREN[module])
        row['fast_aes_bundle'] = True
    if module in DES_TOP_CHILDREN and manifest.stem == '1.4-00022':
        dependencies = tuple(Path(source).with_name(name).as_posix() for name in DES_TOP_CHILDREN[module])
        row['des_top_bundle'] = True
    if module == 'round' and manifest.stem == '1.4-00022':
        dependencies = (Path(source).with_name('sboxes.v').as_posix(),)
    if module in ULTRAEMBEDDED_CACHE_MODULES and manifest.stem == '1.4-00025':
        names = ('dcache_axi_axi',) if module == 'dcache_axi' else (module + '_tag_ram', module + '_data_ram')
        dependencies = tuple(Path(source).with_name(name + '.v').as_posix() for name in names)
    timed_project = manifest.stem in ('1.2-00032', '1.4-00028', '1.4-00029')
    timed_key = source == 'rtl/verilog/aes_key_expand_128.v' and timed_project
    timed_cipher = (source == 'rtl/verilog/aes_cipher_top.v' and manifest.stem in ('1.2-00032', '1.4-00028')
                    or source == 'rtl/verilog/aes_inv_cipher_top.v' and manifest.stem == '1.4-00029')
    if timed_key or timed_cipher:
        dependencies = ('rtl/verilog/aes_rcon.v', 'rtl/verilog/aes_sbox.v')
        if timed_cipher:
            dependencies = ('rtl/verilog/aes_key_expand_128.v', *dependencies)
            if module == 'aes_inv_cipher_top':
                dependencies += ('rtl/verilog/aes_inv_sbox.v',)
            row['timed_cipher'] = True
        timescale = 'rtl/verilog/timescale.v'
        prefix = 'private/upstream/payload/source/' if task == '1.2' else 'payload/source/'
        clock_file = artifacts.verify_asset(root, entries[prefix + timescale])
        if timescale in owned or clock_file.read_text().strip() != '`timescale 1ns / 10ps':
            raise ValueError('The timed AES build requires its frozen 1 ns timescale')
        row['timed_aes'] = True
    if dependencies:
        prefix = 'private/reference/' if task == '1.2' else 'payload/source/'
        for relative in dependencies:
            if relative not in owned:
                raise ValueError('The active project dependencies must bind the candidate sources')
            dependency = entries.get(prefix + relative)
            if dependency is None:
                dependency = entries['private/reference/' + relative]
            artifacts.verify_asset(root, dependency)
            row['source_files'].append({**dependency, 'relative': relative})
        row['joined_project_sources'] = True
    return row


DATAPATH_SEPARATOR = b'\n// RTLBenchLS DataPath source boundary\n'


def project_event_dependencies(root, row, task, binding, selected, module):
    """Bind each compiled child to an independently owned path in this project."""
    crossbar = ['rtl/axicb_round_robin.sv', 'rtl/axicb_round_robin_core.sv']
    paths = {'DataPath': ['verilog/lib/register.v', 'verilog/rtl/regfile.v', 'verilog/rtl/alu.v'],
             'i2c_master_wbs_16': ['rtl/i2c_master.v', 'rtl/axis_fifo.v'],
             'i2c_master_wbs_8': ['rtl/i2c_master.v', 'rtl/axis_fifo.v'],
             'i2c_slave_axil_master': ['rtl/i2c_slave.v'], 'i2c_slave_wbm': ['rtl/i2c_slave.v'],
             'i2c_master_axil': ['rtl/i2c_master.v', 'rtl/axis_fifo.v'], 'arp_cache': ['rtl/lfsr.v'], 'axicb_mst_switch_rd': crossbar,
             'axicb_mst_switch_wr': crossbar + ['rtl/axicb_scfifo.sv', 'rtl/axicb_scfifo_ram.sv', 'rtl/axicb_scfifo_regfile.sv'],
             'uart_mmio': ['src/common/uart_tx.v', 'src/common/uart_rx.v'],
             'KeyExpantion': ['rtl/RoundKeyGen.v', 'rtl/SubBytes.v', 'rtl/SBox.v'],
             'sha256_core': ['src/rtl/sha256_k_constants.v', 'src/rtl/sha256_w_mem.v'],
             'SubBytes': ['rtl/SBox.v']}[module]
    dependencies = selected['project_dependencies']
    if [r['path'] for r in dependencies] != paths:
        raise ValueError('The formal point needs the complete ordered project source closure')
    files = list(row['source_files'])
    for child in dependencies:
        entry = project_source_binding(root, task, binding, {**selected, 'candidate_path': child['path']},
                                       selected['payload_manifest'], module, child['sha256'])
        files.extend(entry['source_files'])
    return {**row, 'source_files': files, 'joined_project_sources': True}


def vhdl_fpu_project_binding(root, row, task, binding, selected, module):
    if task != '1.4' or module not in VHDL_FPU_MODULES or row['project_rtl_path'] != module + '.vhd':
        raise ValueError('Use the original Round-trip VHDL FPU source')
    dependencies = selected.get('project_dependencies', [])
    if [item['path'] for item in dependencies] != ([] if module == 'sqrt' else ['fpupack.vhd']):
        raise ValueError('The FPU proof must receive the complete original VHDL package closure')
    files = list(row['source_files'])
    for child in dependencies:
        entry = project_source_binding(root, task, binding, {**selected, 'candidate_path': child['path']},
                                       selected['payload_manifest'], module, child['sha256'])
        files.extend(entry['source_files'])
    return {**row, 'source_files': files, 'joined_project_sources': bool(dependencies), 'vhdl_fpu_leaf': True}


def mips_bus_project_sources(root, row, task, binding, selected):
    """Rebuild the bus from the entire ordered candidate-owned original project."""
    manifest = artifacts.safe_path(root, selected['payload_manifest'])
    payload = json.loads(manifest.read_bytes())
    owners = {entry['name']: entry for entry in payload['files']}
    ownership = owners['public/output_contract.json' if task == '1.2' else 'case.json']
    contract = json.loads(artifacts.verify_asset(root, ownership).read_bytes())
    if task == '1.2':
        paths = {entry['path'] for entry in contract['required_files']}
    else:
        paths = set(contract['source_closure']) - set(contract.get('private_golden_support_files', []))
    ordered = selected['bus_project_sources']
    if len(ordered) != len(paths) or {item['path'] for item in ordered} != paths:
        raise ValueError('The bus scorer requires every submitted project source')
    files = []
    for item in ordered:
        child = project_source_binding(root, task, binding, {**selected, 'candidate_path': item['path']},
                                       selected['payload_manifest'], 'simple_bus', item['sha256'])
        files.extend(child['source_files'])
    return {**row, 'source_files': files, 'joined_project_sources': True, 'bus_project_sources': True}


def module_donor_binding(root, task, binding, proof, expected_manifest, package):
    """Bind a fixed project point to a qualified standalone module contract."""
    donor = package['source_binding']
    selected = project_source_binding(root, task, binding, proof, expected_manifest,
                                      package['top'], proof['source_sha256'])
    runtime_schema = package.get('project_completion_runtime', {}).get('schema')
    if (runtime_schema == 'rtl_benchls.single_unit_project_completion.v1'
            and package['browser_id'] == '2.2-00033'):
        return divider_project_binding(root, task, selected, proof, expected_manifest, package)
    if runtime_schema == 'rtl_benchls.fixed_source_project_completion.v1':
        contract = package['project_completion_contract']
        sources = contract['formal_unit']['source_files']
        target = selected['project_rtl_path']
        if package['browser_id'] == '2.2-00034':
            return multiplier_project_binding(root, task, selected, proof, expected_manifest, package)
        if (package['browser_id'] != '2.2-00026' or package['top'] != 'sm_control'
                or Path(expected_manifest).stem != {'1.2': '1.2-00023', '1.4': '1.4-00043'}[task]
                or target != contract['target_path'] or sources != ['src/sm_cpu.v', 'src/sm_register.v']
                or proof['compiled_reference_sha256'] != donor['source_sha256']):
            raise ValueError('The project does not bind the reviewed SchoolMIPS controller compilation')
        context = json.loads(artifacts.safe_path(root, expected_manifest).read_text())
        files = {entry['name']: entry for entry in context['files']}
        prefix = 'private/reference/' if task == '1.2' else 'payload/source/'
        for path in ('src/sm_register.v', 'src/sm_cpu.vh'):
            entry = files.get(prefix + path) or files.get('public/specification/support/' + Path(path).name)
            if (entry is None or artifacts.digest(artifacts.verify_asset(root, entry))
                    != package['files']['fixed_project/' + path]['sha256']):
                raise ValueError('A fixed controller source differs from the fully qualified context')
        return {**selected, 'fixed_source_completion': True}
    if proof['source_sha256'] != donor['source_sha256']:
        project_source, = selected['source_files']
        actual = artifacts.verify_asset(root, project_source).read_bytes()
        archived_source = artifacts.safe_path(root, donor['source_asset'])
        if artifacts.digest(archived_source) != donor['source_sha256']:
            raise ValueError('The qualified donor source changed')
        archived = archived_source.read_bytes()
        if actual.replace(b'\r\n', b'\n') != archived.replace(b'\r\n', b'\n'):
            raise ValueError('The project source differs from its qualified donor beyond line endings')
    return selected


def multiplier_project_binding(root, task, selected, proof, manifest, package):
    contract = package['project_completion_contract']
    if (Path(manifest).stem not in ULTRAEMBEDDED_PROJECTS[task] or package['top'] != 'riscv_multiplier'
            or selected['project_rtl_path'] != MULTIPLIER_PATH
            or contract['target_path'] != MULTIPLIER_PATH
            or contract['formal_unit']['source_files'] != [MULTIPLIER_PATH]
            or contract['formal_unit']['reset_semantics'] != 'asynchronous active-high'
            or proof['compiled_reference_sha256'] != package['source_binding']['source_sha256']
            or proof['active_parameters'] != {'MULT_STAGES': 2}):
        raise ValueError('The project does not bind the qualified two-stage multiplier')
    entries = {entry['name']: entry for entry in json.loads(artifacts.safe_path(root, manifest).read_text())['files']}
    source = ('private/upstream/payload/source/' if task == '1.2' else 'payload/source/') + MULTIPLIER_HEADER
    header = entries[source]
    if (header['sha256'] != package['files']['fixed_project/' + MULTIPLIER_HEADER]['sha256']
            or artifacts.digest(artifacts.verify_asset(root, header)) != proof['header_sha256']):
        raise ValueError('The original active multiplier macro context changed')
    if task == '1.4':
        ownership = json.loads(artifacts.verify_asset(root, entries['case.json']).read_text())
        if (MULTIPLIER_HEADER not in set(ownership['source_closure'])
                or MULTIPLIER_HEADER in ownership.get('private_golden_support_files', [])):
            raise ValueError('The Round-trip candidate must own both multiplier input files')
        selected = {
            **selected, 'header_files': [{**header, 'relative': MULTIPLIER_HEADER}],
            'candidate_header': MULTIPLIER_HEADER, 'multiplier_replay': proof['multiplier_replay'],
        }
        artifacts.verify_asset(root, proof['multiplier_replay']['bench'])
        artifacts.verify_asset(root, proof['multiplier_replay']['observations'])
    return {**selected, 'fixed_source_completion': True}


def divider_project_binding(root, task, selected, proof, manifest, package):
    formal = package['project_completion_contract']['formal_unit']
    browser = Path(manifest).stem
    top = 'riscv_top' if browser == '1.4-00025' else 'riscv_tcm_top'
    if (browser not in ULTRAEMBEDDED_PROJECTS[task] or package['top'] != 'riscv_divider'
            or selected['project_rtl_path'] != DIVIDER_PATH or formal['source_files'] != [DIVIDER_PATH]
            or formal['clock'] != 'clk_i' or formal['reset_expression'] != 'rst_i'
            or formal['reset_semantics'] != 'asynchronous active-high' or formal['parameters']
            or proof['active_parameters'] or proof['active_instances'] != [f'{top}.u_core.u_div']
            or proof['compiled_reference_sha256'] != package['source_binding']['source_sha256']):
        raise ValueError('The project must bind its qualified divider instance and reset')
    entries = {entry['name']: entry for entry in json.loads(artifacts.safe_path(root, manifest).read_text())['files']}
    prefix = 'private/upstream/payload/source/' if task == '1.2' else 'payload/source/'
    header = entries[prefix + MULTIPLIER_HEADER]
    if (proof['header_sha256'] != header['sha256']
            or header['sha256'] != package['files']['fixed_project/' + MULTIPLIER_HEADER]['sha256']):
        raise ValueError('The original divider opcode header differs from the qualified context')
    artifacts.verify_asset(root, header)
    if task == '1.4':
        ownership = json.loads(artifacts.verify_asset(root, entries['case.json']).read_text())
        if (MULTIPLIER_HEADER not in ownership['source_closure']
                or MULTIPLIER_HEADER in ownership.get('private_golden_support_files', [])):
            raise ValueError('The Round-trip candidate must own the divider opcode header')
        replay = proof['divider_replay']
        if replay['port'] != 'writeback_valid_o':
            raise ValueError('The divider replay must observe its public writeback valid pin')
        artifacts.verify_asset(root, replay['bench'])
        artifacts.verify_asset(root, replay['observations'])
        selected = {**selected, 'header_files': [{**header, 'relative': MULTIPLIER_HEADER}],
                    'candidate_header': MULTIPLIER_HEADER, 'divider_replay': replay}
    return selected


def i2c_slave_binding(root, point, task, binding, proof, expected_manifest, package):
    browser_id = I2C_SLAVE_POINTS[point][task]
    if (Path(expected_manifest).stem != browser_id or binding['point_id'] != 'i2c_slave'
            or proof['candidate_path'] != 'rtl/i2c_slave.v'):
        raise ValueError('The I2C slave point must bind its original project and candidate path')
    row = project_source_binding(root, task, binding, proof, expected_manifest,
                                 'i2c_slave', proof['source_sha256'])
    return {**row, 'package': package}


def arp_transmitter_binding(root, task, binding, proof, expected_manifest):
    if (Path(expected_manifest).stem != ARP_TX_CASES[task] or binding['point_id'] != 'arp_eth_tx'
            or proof['candidate_path'] != 'rtl/arp_eth_tx.v'):
        raise ValueError('The ARP proof must bind the original project and candidate source')
    row = project_source_binding(root, task, binding, proof, expected_manifest,
                                 'arp_eth_tx', proof['source_sha256'])
    profiles = arp_transmitter_profiles(root, row, proof)
    return {**row, 'package': profiles[0]['package']}, profiles


def pcie_dma_read_binding(root, task, binding, proof, expected_manifest, package_path, package):
    mode = package['runtime_modes'][task]
    if (Path(expected_manifest).stem != PCIE_DMA_READ_CASES[task] or binding['point_id'] != 'dma_if_axi_rd'
            or proof['candidate_path'] != 'rtl/dma_if_axi_rd.v' or package['top'] != 'dma_if_axi_rd'
            or package['mode'] != 'pcie_dma_read_event'
            or package['contract']['public_output_bits'] != 311
            or package['contract']['source_state_bits'] != 22979
            or set(package['runtime_modes']) != set(PCIE_DMA_READ_CASES)
            or mode['controls']['positive']['golden']['sha256'] != proof['source_sha256']
            or mode['controls']['negative']['golden']['sha256'] != proof['source_sha256']
            or mode['active_instances'] != proof['active_instances']):
        raise ValueError('The PCIe DMA read evaluator must bind the exact active project scope')
    row = project_source_binding(root, task, binding, proof, expected_manifest,
                                 package['top'], proof['source_sha256'])
    return {**row, 'package': package_path}


AXI_DMA_EVENT_POINTS = {'shared-00002/formal/axi_dma_rd', 'shared-00002/formal/axi_dma_wr'}
DEFAULT_AND_CONFIGURED = {
    'shared-00041/formal/pit_prescale': (PIT_DEFAULT_PACKAGE, {'bypass'}),
    'shared-00030/formal/rxuart': (
        '51fe961db09c322ba2d54f69a91b2f215963e73c899e072670c7ded1d6354deb', set()),
    'shared-00030/formal/txuart': (
        'e6138ca26c991b278dff52e51ccb57dc836eb3d36a396688cf01d37998e60d71', set()),
    'shared-00003/formal/axi_fifo_rd': (
        'f1608926ba83e0530cc8c02db89c60e9ad4678e22452589407af95f186c4d471', set()),
    'shared-00003/formal/axi_fifo_wr': (
        '4b1d4dd47bffd9a8a54a17027572f7916af134d300a18033ff33e0bb148a94e4', set()),
    'shared-00004/formal/axi_register_rd': (
        '2a7de9b66d81ed8e7bf460236f6becadfa6d88b7a39ab5eedf36c5dd38d70b37', set()),
    'shared-00004/formal/axi_register_wr': (
        '0369e9e14d6505bc2984df1527ae0ff59ac1851fab605ed96956d39fff2941dc', set()),
    'shared-00018/formal/axicb_round_robin_core': (
        '27aff5aa3e92ef3dda10d0cc4aae4dd86a12f1ceaed883b21acbadb5696bece2', {'5', '8'}),
}
MODE_EVENT_PROFILES = {
    **{point: {'original'} for point in VGA_COMPONENT_POINTS},
    "shared-00009/formal/dma_if_axi_wr": {"axi64"},
    'shared-00010/formal/i2c_master_axil': {'active_fifo'},
    'shared-00011/formal/i2c_master_wbs_16': {'project'},
    'shared-00012/formal/i2c_slave_axil_master': {'project'},
    'shared-00013/formal/i2c_slave_wbm': {'project'},
    'shared-00021/formal/simple_bus': {'bus'},
    **{point: {'0', '1'} for point in AXI_DMA_EVENT_POINTS},
    ARP_TX_POINT: {'8', '64'},
    'shared-00001/formal/arp_eth_rx': {'8', '64'},
    'shared-00001/formal/arp_cache': set(),
    'shared-00005/formal/axil_adapter_rd': {'0', '1', '2'},
    'shared-00005/formal/axil_adapter_wr': {'0', '1', '2'},
    'shared-00006/formal/axil_cdc_rd': set(),
    'shared-00006/formal/axil_cdc_wr': set(),
    'shared-00028/formal/ftdi_245fifo_fsm': set(),
    FTDI_ASYNC_FIFO_POINT: {'1.2': {'dw9', 'dw10', 'dw36', 'dw37'}, '1.4': {'dw9', 'dw10'}},
    UART_RX_POINT: {'uart2axi4', 'uart_increment'},
    UART_TX_POINT: {'tx_fifo_0', 'tx_fifo_9', 'tx_fifo_18'},
    UART_PARENT_POINT: {'uart2axi4'},
    SPI_CONTROLLER_POINT: {'controller'},
    MC_TIMING_POINT: {'timing'},
    SDRC_BANK_POINT: {'bank32'},
    I2C_TO_WB_INTERFACE_POINT: {'1.4': {'wishbone32'}},
    'shared-00016/formal/ifu_compress_ctl': {'instruction'},
    **{point: {'pit'} for point in PIT_CONTROL_POINTS},
    **{point: {'columns'} for point in AES_COLUMN_POINTS},
    **{point: {'bus'} for point in SHARED_BUS_PROFILE_POINTS},
    AES_KEY_SCHEDULE_POINT: {'bus'},
    I2C_BYTE_CONTROLLER_POINT: {'bus'},
    DES_KEY_SHIFT_POINT: {'1.4': {'shift'}},
    DES_ROUND_POINT: {'1.4': {'round'}},
    **{point: ({'1.4': {'timed_cipher'}} if point.startswith('roundtrip-') else {'timed_cipher'})
       for point in TIMED_CIPHER_POINTS},
    **{point: ({'1.4': {'project_trace'}} if point.startswith('roundtrip-') else {'project_trace'})
       for point in TRACE_PROJECT_POINTS},
    **{point: ({'1.4': {'project_trace'}} if point.startswith('roundtrip-') else {'project_trace'})
       for point in ULTRAEMBEDDED_CPU_POINTS},
    **{point: {'crossbar_profiles'} for point in CROSSBAR_PROFILE_POINTS},
    **{point: {'veer_firmware'} for point in VEER_FIRMWARE_POINTS},
    **{point: {'1.4': {'fast_aes'}} for point in FAST_AES_POINTS},
    **{point: {'1.4': {'des_top'}} for point in DES_TOP_POINTS},
    EVENSGN_EXECUTE_POINT: {'execute'},
    **{point: {'pipeline'} for point in EVENSGN_LATCH_POINTS},
    TINYGPU_ALU_POINT: {'arithmetic'},
    **{point: {'controller'} for point in TINYGPU_CONTROLLER_POINTS},
    'shared-00027/formal/riscv_decoder': {'decode'},
    'roundtrip-00025/formal/riscv_decoder': {'1.4': {'decode'}},
    **{point: {'1.4': {'cache'}} for point in ULTRAEMBEDDED_CACHE_POINTS},
    'shared-00028/formal/axi_stream_packing': {
        '1.2': {'ew_0_submit_0', 'ew_0_submit_1', 'ew_2_submit_1'},
        '1.4': {'ew_0_submit_0', 'ew_0_submit_1'},
    },
    'shared-00033/formal/cordic': set(),
    'shared-00033/formal/rotator': set(),
    'shared-00033/formal/signed_shifter': {str(distance) for distance in range(15)},
}

MIPS_BUS_POINTS = {'shared-00021/formal/simple_bus', *(f'roundtrip-{n:05d}/formal/simple_bus' for n in range(46, 51))}


EARLY_MIPS_POINTS = {
    f'roundtrip-{project:05d}/formal/{module}'
    for project in (45, 46, 47) for module in ('alu', 'maindec', 'hazard')
} | {'roundtrip-00048/formal/maindec'}


def fixed_bindings(root):
    existing = {(row['task_id'], row['case_id'], row['id']): row
                for row in artifacts.read_rows(root / INDEX)}
    seen, resolved = set(), []
    direct_payloads = None
    project_payloads = None
    module_packages = {}
    for fixed in artifacts.read_rows(root / FIXED_INDEX):
        point_id = fixed['point_id']
        shared = re.fullmatch(r'shared-\d{5}/formal/[A-Za-z_][A-Za-z_0-9$]*', point_id)
        roundtrip = re.fullmatch(r'roundtrip-\d{5}/formal/[A-Za-z_][A-Za-z_0-9$]*', point_id)
        if (fixed['schema'] != 'rtl_benchls.fixed_project_formal_point.v1' or point_id in seen
                or not (shared or roundtrip) or not re.fullmatch(r'[a-f0-9]{64}', fixed['contract_sha256'])):
            raise ValueError('Invalid or duplicate fixed formal project point')
        seen.add(point_id)
        modes = {'1.2', '1.4'} if shared else {'1.4'}
        if set(fixed['modes']) != modes:
            raise ValueError('The fixed formal point has the wrong set of project modes')
        proof = json.loads(artifacts.verify_asset(root, fixed['qualification']).read_text())
        if (proof['point_id'], proof['contract_sha256'], set(proof['modes'])) != (
                point_id, fixed['contract_sha256'], modes):
            raise ValueError('Fixed formal qualification does not bind this point')
        paired = proof.get('paired_direct_payload')
        module_donor = proof.get('module_donor', False)
        module_parameters = proof.get('active_module_parameters')
        if module_parameters is not None and (
                not module_donor or point_id != SDRC_REQUEST_POINT or module_parameters != SDRC_REQUEST_PARAMETERS
                or not re.fullmatch(r'[a-f0-9]{64}', proof['active_module_package_sha256'])
                or not re.fullmatch(r'[a-f0-9]{64}', proof['active_module_archive_audit_sha256'])):
            raise ValueError('The active module parameters do not match the reviewed SDRAM project')
        i2c_slave = point_id in I2C_SLAVE_POINTS
        arp_transmitter = point_id == ARP_TX_POINT and 'mode_packages' not in proof
        pcie_dma_read = point_id == PCIE_DMA_READ_POINT
        if arp_transmitter:
            if (module_donor or paired is not None or proof.get('active_profile') or proof.get('parameter_profiles')
                    or 'package' in proof):
                raise ValueError('The ARP proof requires separately bound packages for both project modes')
            if project_payloads is None:
                project_payloads = frozen_project_payloads(root)
            arp_transmitter_cross_mode(root, proof)
        if pcie_dma_read:
            if module_donor or paired is not None or proof.get('active_profile') or proof.get('parameter_profiles'):
                raise ValueError('The PCIe DMA read point requires its initialized event evaluator')
            if project_payloads is None:
                project_payloads = frozen_project_payloads(root)
            pcie_package = artifacts.load_package(root, proof['package'])
        if i2c_slave:
            if (module_donor or paired is not None or proof.get('active_profile')
                    or not proof.get('parameter_profiles')
                    or proof['package'] != proof['parameter_profiles'][0]['package']):
                raise ValueError('The I2C slave requires one common set of active filter proofs')
            if project_payloads is None:
                project_payloads = frozen_project_payloads(root)
        if module_donor:
            if paired or proof.get('parameter_profiles') or proof.get('active_profile'):
                raise ValueError('A module donor requires a standalone active default profile')
            package_path = proof['package']
            if package_path not in module_packages:
                package = artifacts.load_package(root, package_path)
                if (package['schema'] != 'rtl_benchls.module_formal_package.v1'
                        or package['proof_mode'] not in ('defined_output_combinational',
                                                         'complete_event_transition_sec')
                        or package['defines']):
                    raise ValueError('Unsupported standalone module donor proof')
                if package['proof_mode'] == 'complete_event_transition_sec':
                    event = package['event_contract']
                    if event['reset_assumptions'] or event['clock_constraints'] or event.get('negative_trace'):
                        raise ValueError('A sequential donor must cover the original unrestricted event domain')
                module_packages[package_path] = package
            package = module_packages[package_path]
            if module_parameters is not None and (
                    package['browser_id'] != '2.2-00083' or package['top'] != 'sdrc_req_gen'
                    or package['output_bits'] != 46):
                raise ValueError('The active SDRAM profile must use the archived request-generator proof')
            if project_payloads is None:
                project_payloads = frozen_project_payloads(root)
        if paired is not None:
            if not shared or proof.get('parameter_profiles') or proof.get('active_profile'):
                raise ValueError('Paired proof reuse requires one common archived module profile')
            roundtrip_binding = fixed['modes']['1.4']
            retained = existing[('1.4', roundtrip_binding['case_id'], roundtrip_binding['point_id'])]
            direct_case = fixed['modes']['1.2']['case_id']
            if ('1.2', direct_case, fixed['modes']['1.2']['point_id']) in existing:
                raise ValueError('A paired proof cannot replace an existing Direct binding')
            if direct_payloads is None:
                direct_payloads = frozen_project_payloads(root, ('1.2',))
            paired_row = paired_direct_binding(root, retained, direct_case, paired,
                                               direct_payloads['1.2', direct_case])
        if shared and (proof.get('parameter_profiles') or proof.get('active_profile')):
            direct, roundtrip_mode = (proof['modes'][task] for task in ('1.2', '1.4'))
            parameters = 'active_parameters' if proof.get('active_profile') or i2c_slave else 'active_widths'
            for field in (parameters, 'active_instances', 'source_sha256'):
                if direct[field] != roundtrip_mode[field]:
                    raise ValueError('The shared parameter proof must cover the same active source and parameters')
        mode_packages = proof.get('mode_packages')
        if mode_packages is not None:
            if point_id not in MODE_EVENT_PROFILES or set(mode_packages) != modes or 'package' in proof:
                raise ValueError('Invalid per-mode project packages')
            contracts = {task: artifacts.load_package(root, path)['contract'] for task, path in mode_packages.items()}
            profiles = MODE_EVENT_PROFILES[point_id]
            expected = profiles if isinstance(profiles, dict) else {task: profiles for task in modes}
            if any(set(contract.get('active_profiles', ())) != expected[task]
                   for task, contract in contracts.items()):
                raise ValueError('The proof must score every original configuration in each mode')
            comparisons = [contract['calibrated_licensed_inputs'] for contract in contracts.values()]
            if not isinstance(profiles, dict) and comparisons[0] != comparisons[1]:
                raise ValueError('The project modes require identical licensed comparisons')
        packages = set()
        for task, binding in fixed['modes'].items():
            selected = proof['modes'][task]
            key = task, binding['case_id'], binding['point_id']
            arp_profiles = None
            if point_id in EARLY_MIPS_POINTS:
                if key in existing:
                    raise ValueError('Early MIPS points must retain their own project binding')
                if project_payloads is None:
                    project_payloads = frozen_project_payloads(root)
                module = point_id.rsplit('/', 1)[1]
                qualified = artifacts.load_package(root, proof['package'])
                expected_mode = 'timed_mips_hazard' if module == 'hazard' else 'early_mips_combinational'
                if (qualified['mode'] != expected_mode or qualified['top'] != module
                        or any(control['golden']['sha256'] != selected['source_sha256']
                               for control in qualified['controls'].values())):
                    raise ValueError('The MIPS source differs from the calibrated project controls')
                row = project_source_binding(root, task, binding, selected, project_payloads[task, binding['case_id']],
                                             module, selected['source_sha256'])
                row['package'] = proof['package']
            elif mode_packages is not None or point_id in TIMED_AES_POINTS or point_id in VEER_EH1_ARITHMETIC_POINTS or point_id in ('shared-00010/formal/i2c_master_axil', 'roundtrip-00011/formal/i2c_master_wbs_8') or point_id in I2C_MASTER_POINTS or point_id in MIPS_BUS_POINTS or point_id in AXI_DMA_EVENT_POINTS or point_id in ADI_DMAC_POINTS or point_id in DEFAULT_AND_CONFIGURED or point_id in TURBO8051_ARITHMETIC or point_id in TURBO8051_CONTROL_POINTS or point_id in EARLY_MIPS_PERIPHERALS or point_id in VHDL_FPU_POINTS or point_id in ('roundtrip-00023/formal/ControlPath', 'roundtrip-00023/formal/RegFile', 'roundtrip-00023/formal/DataPath', 'shared-00009/formal/dma_if_axi_wr', 'shared-00022/formal/cia_serial', 'shared-00022/formal/cia_timer', 'shared-00022/formal/cia_tod',
                              'shared-00023/formal/sm_alu', 'shared-00023/formal/sm_register_file', 'shared-00031/formal/MixColumns', 'shared-00020/formal/decoder',
                              'shared-00020/formal/osr', 'shared-00021/formal/irq_controller',
                              'shared-00021/formal/timer_mmio', 'shared-00021/formal/uart_mmio',
                              'shared-00031/formal/SubBytes', 'shared-00031/formal/KeyExpantion', 'shared-00025/formal/sha256_core', 'shared-00044/formal/sdrc_xfr_ctl', 'roundtrip-00039/formal/host_interface', 'shared-00001/formal/arp_cache',
                              'roundtrip-00033/formal/i2c_to_wb_fsm',
                              'shared-00035/formal/fpu_exceptions', 'shared-00035/formal/fpu_add',
                              'shared-00035/formal/fpu_sub', 'shared-00035/formal/fpu_div', 'shared-00035/formal/fpu_mul',
                              'shared-00018/formal/axicb_mst_switch_rd', 'shared-00018/formal/axicb_mst_switch_wr',
                              'shared-00007/formal/axil_reg_if_rd', 'shared-00007/formal/axil_reg_if_wr'):
                if key in existing:
                    raise ValueError('The standalone proof must retain its candidate-owned project binding')
                if project_payloads is None:
                    project_payloads = frozen_project_payloads(root)
                point_package = mode_packages[task] if mode_packages else proof['package']
                qualified = artifacts.load_package(root, point_package)
                module = point_id.rsplit('/', 1)[1]
                mode = {'dma_if_axi_wr': 'pcie_dma_write_project', 'DataPath': 'single_cycle_datapath', 'ControlPath': 'single_cycle_controlpath', 'signed_shifter': 'cordic_signed_shifter',
                        'sm_alu': 'schoolmips_alu', 'cia_serial': 'cia_project', 'cia_timer': 'cia_project', 'cia_tod': 'cia_project', 'sm_register_file': 'schoolmips_register_file', 'RegFile': 'single_cycle_regfile', 'i2c_master': 'i2c_master_project',
                        'i2c_master_axil': 'i2c_axil_project', 'i2c_master_wbs_16': 'i2c_wrapper_project', 'i2c_master_wbs_8': 'i2c_wrapper_project',
                        'i2c_slave_axil_master': 'i2c_wrapper_project', 'i2c_slave_wbm': 'i2c_wrapper_project',
                        'simple_bus': 'mips_project_bus',
                        'pit_prescale': 'pit_bypass',
                        'oc8051_multiply': 'turbo8051_arithmetic',
                        'oc8051_divide': 'turbo8051_arithmetic',
                        'oc8051_alu': 'turbo8051_control',
                        'oc8051_decoder': 'turbo8051_control',
                        'oc8051_tc': 'turbo8051_control',
                        'oc8051_uart': 'turbo8051_control',
                        'address_generator': 'adi_dmac_data_path',
                        'axi_dmac_resize_src': 'adi_dmac_data_path',
                        'request_generator': 'adi_dmac_data_path',
                        'axi_dmac_response_manager': 'adi_dmac_data_path',
                        'axi_dmac_reset_manager': 'adi_dmac_data_path',
                        'request_arb': 'adi_dmac_data_path',
                        'data_mover': 'adi_dmac_data_path',
                        'src_fifo_inf': 'adi_dmac_data_path',
                        'dest_fifo_inf': 'adi_dmac_data_path',
                        'src_axi_mm': 'adi_dmac_data_path',
                        'dest_axi_mm': 'adi_dmac_data_path',
                        'oc8051_int': 'turbo8051_control',
                        'MixColumns': 'aes_mixcolumns_project',
                        'decoder': 'pio_decoder_project'}.get(
                    module, 'project_event_profile')
                row = project_source_binding(root, task, binding, selected, project_payloads[task, binding['case_id']],
                                             module, selected['source_sha256'])
                expected_source = selected['source_sha256']
                if point_id in ULTRAEMBEDDED_DECODER_POINTS | ULTRAEMBEDDED_CPU_POINTS:
                    original = b'\n'.join(artifacts.verify_asset(root, f).read_bytes() for f in row['source_files'])
                    header = artifacts.verify_asset(root, row['decoder_header']).read_bytes()
                    expected_source = hashlib.sha256(decoder_rtl(original, header)).hexdigest()
                elif header := row.get('adi_dmac_header'):
                    original = b'\n'.join(artifacts.verify_asset(root, item).read_bytes()
                                          for item in row['source_files'])
                    response = row.get('adi_dmac_response_header')
                    response_data = artifacts.verify_asset(root, response).read_bytes() if response else None
                    expected_source = hashlib.sha256(adi_dmac_address_rtl(
                        original, artifacts.verify_asset(root, header).read_bytes(), response_data)).hexdigest()
                elif point_id in ADI_DMAC_POINTS and row.get('joined_project_sources'):
                    expected_source = hashlib.sha256(b'\n'.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id == UART_PARENT_POINT:
                    expected_source = hashlib.sha256(UART_SOURCE_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in CROSSBAR_PROFILE_POINTS:
                    expected_source = hashlib.sha256(CROSSBAR_PROFILE_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in VEER_FIRMWARE_POINTS:
                    expected_source = hashlib.sha256(VEER_FIRMWARE_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in TIMED_CIPHER_POINTS:
                    expected_source = hashlib.sha256(TIMED_CIPHER_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in TIMED_AES_POINTS:
                    expected_source = hashlib.sha256(TIMED_AES_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id == SDRC_BANK_POINT:
                    expected_source = hashlib.sha256(SDRC_BANK_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id == AES_KEY_SCHEDULE_POINT:
                    expected_source = hashlib.sha256(AES_KEY_SCHEDULE_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id == I2C_BYTE_CONTROLLER_POINT:
                    expected_source = hashlib.sha256(I2C_CONTROLLER_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in TRACE_PROJECT_POINTS:
                    expected_source = hashlib.sha256(TRACE_PROJECT_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in FAST_AES_POINTS:
                    expected_source = hashlib.sha256(FAST_AES_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in DES_TOP_POINTS:
                    expected_source = hashlib.sha256(DES_TOP_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id == DES_ROUND_POINT:
                    expected_source = hashlib.sha256(DES_ROUND_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                elif point_id in ULTRAEMBEDDED_CACHE_POINTS:
                    expected_source = hashlib.sha256(ULTRAEMBEDDED_CACHE_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                if point_id in VHDL_FPU_POINTS:
                    mode = 'vhdl_fpu_leaf'
                    row = vhdl_fpu_project_binding(root, row, task, binding, selected, module)
                    expected_source = hashlib.sha256(VHDL_FPU_SEPARATOR.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                if point_id in MIPS_BUS_POINTS:
                    row = mips_bus_project_sources(root, row, task, binding, selected)
                    expected_source = hashlib.sha256(b'\n\n'.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                if module in ('DataPath', 'i2c_master_axil', 'i2c_master_wbs_16', 'i2c_master_wbs_8', 'i2c_slave_axil_master', 'i2c_slave_wbm', 'uart_mmio', 'SubBytes', 'KeyExpantion', 'sha256_core', 'arp_cache', 'axicb_mst_switch_rd', 'axicb_mst_switch_wr'):
                    row = project_event_dependencies(root, row, task, binding, selected, module)
                    joiner = DATAPATH_SEPARATOR if module == 'DataPath' else b'\n'
                    expected_source = hashlib.sha256(joiner.join(
                        artifacts.verify_asset(root, item).read_bytes() for item in row['source_files'])).hexdigest()
                if (qualified['mode'] != mode or qualified['top'] != module
                        or any(c['golden']['sha256'] != expected_source for c in qualified['controls'].values())):
                    raise ValueError('The calibrated standalone source differs from the project payload')
                row['package'] = point_package
                if point_id in DEFAULT_AND_CONFIGURED:
                    digest, labels = DEFAULT_AND_CONFIGURED[point_id]
                    donor_path = proof['default_module_package']
                    if donor_path != f'benchmark/evaluation/module_formal/packages/{digest}/package.json':
                        raise ValueError('The default profile must bind the qualified module from the original project')
                    donor = artifacts.load_package(root, donor_path)
                    donor_source = donor['source_binding']['source_sha256']
                    source_matches = donor_source == expected_source
                    if module == 'txuart':
                        # Both scored project sources reproduced the archived default transmitter proof.
                        source_matches = (expected_source == '740162a836b695b4cda844c557a6aa94d02c8a0386f4d40d59c77ebf2f850cba'
                                          and donor_source == 'b307341f0b3ee8c74494ae98474645abf5c556c919ca72a53c2c206b2eb3c4ac')
                    if (donor['top'] != module or not source_matches
                            or set(qualified['contract'].get('active_profiles', ())) != labels):
                        raise ValueError('The submitted project must cover the default and all other active profiles')
                    row['default_module_package'] = donor_path
            elif arp_transmitter:
                if key in existing:
                    raise ValueError('The ARP proof cannot replace a historical binding')
                row, arp_profiles = arp_transmitter_binding(
                    root, task, binding, selected, project_payloads[task, binding['case_id']])
            elif module_donor:
                if key in existing:
                    raise ValueError('A module donor cannot replace a historical binding')
                row = module_donor_binding(root, task, binding, selected,
                                           project_payloads[task, binding['case_id']], package)
                row.update(package=package_path, module_donor=True)
            elif i2c_slave:
                if key in existing:
                    raise ValueError('The I2C proof cannot replace a historical binding')
                row = i2c_slave_binding(root, point_id, task, binding, selected,
                                        project_payloads[task, binding['case_id']], proof['package'])
            elif pcie_dma_read:
                if key in existing:
                    raise ValueError('The PCIe DMA read point cannot replace a historical binding')
                row = pcie_dma_read_binding(root, task, binding, selected,
                                            project_payloads[task, binding['case_id']],
                                            proof['package'], pcie_package)
            else:
                row = paired_row if task == '1.2' and paired is not None else existing[key]
            source_hashes = {entry['relative']: entry['sha256'] for entry in row['source_files']}
            if (binding_digest(row) != binding['sha256'] or row['id'] != binding['point_id']
                    or row['module'] != point_id.rsplit('/', 1)[-1]
                    or selected['case_id'] != row['case_id'] or selected['candidate_path'] != row['project_rtl_path']
                    or selected['source_sha256'] != source_hashes.get(selected['candidate_path'])
                    or not selected['active_instances']
                    or any(not re.fullmatch(r'[a-f0-9]{64}', selected[role]) for role in ('golden', 'faulty'))):
                raise ValueError('The fixed point differs from its verified candidate-owned binding')
            packages.add(row['package'])
            selected_profiles = arp_profiles or parameter_profiles(root, row, proof, selected)
            selected_profile = active_profile(root, row, proof, selected)
            entry = {**row, 'fixed_point_id': point_id}
            if module_parameters is not None:
                if (selected['active_parameters'] != module_parameters
                        or row['project_rtl_path'] != 'rtl/core/sdrc_req_gen.v'):
                    raise ValueError('The active request proof differs from its candidate-owned source')
                entry.update(active_module_parameters=module_parameters,
                             active_module_package_sha256=proof['active_module_package_sha256'])
            if selected_profiles:
                entry['parameter_profiles'] = selected_profiles
            if selected_profile:
                entry['active_profile'] = selected_profile
            resolved.append(entry)
        if not arp_transmitter and packages != (set(mode_packages.values()) if mode_packages else {proof['package']}):
            raise ValueError('Each mode must use the same qualified formal property')
    return resolved


def points(root, task, case):
    selected = [row for row in artifacts.read_rows(root / INDEX)
                if (row['task_id'], row['case_id']) == (task, case)]
    if not selected:
        raise ValueError('This case has no packaged additional formal testpoints')
    if len({row['id'] for row in selected}) != len(selected):
        raise ValueError('Duplicate scored testpoint identifiers')
    return selected


def validate(root):
    expected = frozen_project_payloads(root)
    seen, checked, packages = set(), {}, set()
    rows = artifacts.read_rows(root / INDEX)
    for row in rows:
        identity = row['task_id'], row['case_id']
        point_identity = *identity, row['id']
        if identity not in expected or point_identity in seen:
            raise ValueError('Unknown or duplicate project generation point')
        seen.add(point_identity)
        if (row['payload_manifest'] != expected[identity]
                or artifacts.digest(root / row['payload_manifest']) != row['payload_sha256']):
            raise ValueError('Point is not bound to the frozen case')
        package = artifacts.load_package(root, row['package'], checked)
        if package['top'] != row['module']:
            raise ValueError('Point module differs from the qualified package top')
        if row['package'] not in packages:
            packages.add(row['package'])
        manifest = json.loads((root / row['payload_manifest']).read_text())
        for entry in row['source_files'] + row['header_files']:
            artifacts.safe_path(root, entry['relative'])
            artifacts.verify_asset(root, entry, checked)
            if not any(item['sha256'] == entry['sha256']
                       and (item['name'] == entry['relative']
                            or item['name'].endswith('/' + entry['relative']))
                       for item in manifest['files']):
                raise ValueError('Point source is absent from its frozen parent')
        if not row['source_files'] or row['scored_points'] != 1:
            raise ValueError('A module contributes exactly one scored point')
    summary = json.loads((root / 'benchmark/evaluation/project-generation/summary.json').read_text())
    if summary['additional_formal_point_entries'] != len(rows):
        raise ValueError('Stale project point count')
    if (root / simulation_suites.INDEX).exists():
        simulation_suites.validate(root)
    if (root / simulation_suites.SHARED_INDEX).exists():
        simulation_suites.validate(root, shared=True)
    return {'additional_formal_point_entries': len(rows),
            'cases_with_additional_points': len({(row['task_id'], row['case_id']) for row in rows}),
            'unique_packages': len(packages), 'historical_denominators_changed': False}


def preprocess(root, row, submission, output, iverilog):
    """Compile only submitted source; retained headers provide fixed context."""
    if context := row.get('decoder_header'):
        if context['submitted'] and not submission.is_dir():
            raise ValueError('Stage the submitted decoder and macro header from the project directory')
        path = artifacts.safe_path(submission, row['project_rtl_path']) if submission.is_dir() else submission
        header = (artifacts.safe_path(submission, context['relative']) if context['submitted']
                  else artifacts.verify_asset(root, context))
        candidate = output / 'submitted.v'
        files = {row['project_rtl_path']: path}
        for item in row['source_files'][1:]:
            files[item['relative']] = artifacts.safe_path(submission, item['relative'])
        candidate.write_bytes(decoder_rtl(b'\n'.join(p.read_bytes() for p in files.values()), header.read_bytes()))
        return candidate, {**{n: artifacts.digest(p) for n, p in files.items()}, context['relative']: artifacts.digest(header)}
    if context := row.get('adi_dmac_header'):
        return preprocess_adi_dmac_address(root, row, context, submission, output)
    if row.get('vhdl_fpu_leaf'):
        sources = {item['relative']: artifacts.safe_path(submission, item['relative']).read_bytes()
                   for item in row['source_files']}
        if any(VHDL_FPU_SEPARATOR in contents for contents in sources.values()):
            raise ValueError('Ambiguous VHDL project file boundary')
        combined = output / 'submitted.vhd'
        combined.write_bytes(VHDL_FPU_SEPARATOR.join(sources.values()))
        return combined, {name: hashlib.sha256(contents).hexdigest() for name, contents in sources.items()}
    point = row.get('fixed_point_id')
    if ((point in ADI_DMAC_POINTS and not row.get('joined_project_sources'))
            or point in I2C_MASTER_POINTS | VEER_EH1_ARITHMETIC_POINTS | VGA_COMPONENT_POINTS
            | TURBO8051_ARITHMETIC | TURBO8051_CONTROL_POINTS | PIT_CONTROL_POINTS | AES_COLUMN_POINTS
            | SHARED_BUS_PROFILE_POINTS | EVENSGN_LATCH_POINTS | TINYGPU_CONTROLLER_POINTS | {TINYGPU_ALU_POINT}
            or point in ('roundtrip-00023/formal/ControlPath', 'shared-00033/formal/signed_shifter',
                                     'shared-00023/formal/sm_alu', 'shared-00023/formal/sm_register_file',
                                     'shared-00041/formal/pit_prescale',
                                     'roundtrip-00023/formal/RegFile', 'shared-00009/formal/dma_if_axi_wr',
                                     'roundtrip-00033/formal/i2c_to_wb_fsm', FTDI_ASYNC_FIFO_POINT,
                                     UART_RX_POINT, UART_TX_POINT, I2C_TO_WB_INTERFACE_POINT, DES_KEY_SHIFT_POINT,
                                     EVENSGN_EXECUTE_POINT)):
        # The package applies the calibrated project preprocessor on both backends.
        name = row['project_rtl_path']
        candidate = artifacts.safe_path(submission, name)
        return candidate, {name: artifacts.digest(candidate)}
    if row.get('joined_project_sources'):
        files = {r['relative']: artifacts.safe_path(submission, r['relative']) for r in row['source_files']}
        candidate = output / 'submitted.v'
        chunks = []
        for relative, path in files.items():
            content = path.read_bytes()
            checked_content = content
            if row.get('module') == 'DataPath':
                if DATAPATH_SEPARATOR in content:
                    raise ValueError('Ambiguous DataPath file boundary')
                checked_content = re.sub(rb'(?m)^\s*`[ \t]*include[ \t]+"consts\.vh"[ \t]*$', b'', content)
            if row.get('timed_aes'):
                if TIMED_AES_SEPARATOR in content or TIMED_CIPHER_SEPARATOR in content:
                    raise ValueError('Ambiguous timed AES file boundary')
                checked_content = re.sub(rb'(?m)^\s*`[ \t]*include[ \t]+"timescale\.v"[ \t]*$', b'', content)
            if row.get('veer_firmware_bundle'):
                if VEER_FIRMWARE_SEPARATOR in content:
                    raise ValueError('Ambiguous VeeR project source boundary')
                checked_content = re.sub(rb'(?m)^[ \t]*`[ \t]*include[ \t]+"(?:global\.h|build\.h|pic_map_auto\.h)"[ \t]*(?://[^\n]*)?$', b'', content)
            if re.search(rb'`[ \t]*include\b', checked_content):
                raise ValueError('Unresolved include in submitted project source ' + relative)
            if row['module'] == 'uart2axi4' and UART_SOURCE_SEPARATOR in content:
                raise ValueError('Ambiguous UART file boundary')
            if row['module'] == 'sdrc_bank_ctl' and SDRC_BANK_SEPARATOR in content:
                raise ValueError('Ambiguous SDRAM bank file boundary')
            if row['module'] == 'key_exp' and AES_KEY_SCHEDULE_SEPARATOR in content:
                raise ValueError('Ambiguous AES key schedule file boundary')
            if row['module'] == 'i2c_master_byte_ctrl' and I2C_CONTROLLER_SEPARATOR in content:
                raise ValueError('Ambiguous I2C controller source boundary')
            if row.get('project_trace_bundle') and TRACE_PROJECT_SEPARATOR in content:
                raise ValueError('Ambiguous project trace source boundary')
            if row.get('crossbar_profile_set') and CROSSBAR_PROFILE_SEPARATOR in content:
                raise ValueError('Ambiguous AXI crossbar project source boundary')
            if row.get('fast_aes_bundle') and FAST_AES_SEPARATOR in content:
                raise ValueError('Ambiguous Fast AES project source boundary')
            if row.get('des_top_bundle') and DES_TOP_SEPARATOR in content:
                raise ValueError('Ambiguous DES project source boundary')
            if row['module'] == 'round' and DES_ROUND_SEPARATOR in content:
                raise ValueError('Ambiguous DES round source boundary')
            if row['module'] in ULTRAEMBEDDED_CACHE_MODULES and ULTRAEMBEDDED_CACHE_SEPARATOR in content:
                raise ValueError('Ambiguous UltraEmbedded cache source boundary')
            chunks.append(content)
        separator = b'\n\n' if row.get('bus_project_sources') else b'\n'
        if row.get('module') == 'DataPath':
            separator = DATAPATH_SEPARATOR
        if row['module'] == 'uart2axi4':
            separator = UART_SOURCE_SEPARATOR
        if row.get('timed_aes'):
            separator = TIMED_CIPHER_SEPARATOR if row.get('timed_cipher') else TIMED_AES_SEPARATOR
        if row['module'] == 'sdrc_bank_ctl':
            separator = SDRC_BANK_SEPARATOR
        if row['module'] == 'key_exp':
            separator = AES_KEY_SCHEDULE_SEPARATOR
        if row['module'] == 'i2c_master_byte_ctrl':
            separator = I2C_CONTROLLER_SEPARATOR
        if row.get('project_trace_bundle'):
            separator = TRACE_PROJECT_SEPARATOR
        if row.get('crossbar_profile_set'):
            separator = CROSSBAR_PROFILE_SEPARATOR
        if row.get('veer_firmware_bundle'):
            separator = VEER_FIRMWARE_SEPARATOR
        if row.get('fast_aes_bundle'):
            separator = FAST_AES_SEPARATOR
        if row.get('des_top_bundle'):
            separator = DES_TOP_SEPARATOR
        if row['module'] == 'round':
            separator = DES_ROUND_SEPARATOR
        if row['module'] in ULTRAEMBEDDED_CACHE_MODULES:
            separator = ULTRAEMBEDDED_CACHE_SEPARATOR
        candidate.write_bytes(separator.join(chunks))
        return candidate, {relative: hashlib.sha256(chunk).hexdigest()
                           for relative, chunk in zip(files, chunks)}
    context = output / 'context'
    context.mkdir(parents=True)
    sources = []
    submitted = {}
    source_names = {entry['relative'] for entry in row['source_files']}
    for entry in row['source_files'] + row['header_files']:
        relative = entry['relative']
        destination = artifacts.safe_path(context, relative)
        candidate_header = row.get('candidate_header')
        if relative in source_names or relative == candidate_header:
            original = artifacts.safe_path(submission, relative)
            if not original.is_file():
                raise ValueError('Missing submitted source: ' + relative)
            data = original.read_bytes()
            if candidate_header:
                validate_riscv_includes(data, relative == candidate_header)
            submitted[relative] = artifacts.digest(original)
        else:
            data = artifacts.verify_asset(root, entry).read_bytes()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        if relative in source_names and destination not in sources:
            sources.append(destination)
    directories = sorted({str(path.parent) for path in context.rglob('*') if path.is_file()})
    command = [iverilog, '-g2012', '-E']
    for directory in directories:
        command += ['-I', directory]
    candidate = output / 'submitted.v'
    command += ['-o', str(candidate), *map(str, sources)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    (output / 'preprocess.command.json').write_text(json.dumps(command, indent=2) + '\n')
    (output / 'preprocess.log').write_text(result.stdout + result.stderr)
    if result.returncode != 0:
        raise ValueError('Submitted project preprocessing failed')
    return candidate, submitted


def preprocess_adi_dmac_address(root, row, context, submission, output):
    directory = submission.is_dir()
    if not directory and (row.get('joined_project_sources') or context['submitted']):
        raise ValueError('Stage the complete AXI DMAC point from its submitted project directory')
    sources = {
        item['relative']: artifacts.safe_path(submission, item['relative']) if directory else submission
        for item in row['source_files']
    }
    includes = {}
    for item in (context, row.get('adi_dmac_response_header')):
        if item:
            name = item['relative']
            includes[name] = (artifacts.safe_path(submission, name) if item['submitted']
                              else artifacts.verify_asset(root, item))
    original = b'\n'.join(path.read_bytes() for path in sources.values())
    response = includes.get(ADI_DMAC_RESP_HEADER)
    candidate = output / 'submitted.v'
    candidate.write_bytes(adi_dmac_address_rtl(original, includes[ADI_DMAC_ID_HEADER].read_bytes(),
                                              response.read_bytes() if response else None))
    return candidate, {name: artifacts.digest(path) for name, path in {**sources, **includes}.items()}


def decoder_rtl(source, header):
    """Expand the original decoder include with the header owned by this project mode."""
    validate_riscv_includes(source, header=False)
    validate_riscv_includes(header, header=True)
    include = re.compile(rb'(?m)^[ \t]*`include[ \t]+"riscv_defs\.v"[ \t]*$')
    return include.sub(lambda _: header, source)


def validate_riscv_includes(raw, header):
    text = raw.decode()
    # Strings and comments cannot introduce source paths to the preprocessor.
    # Keep the one fixed include directive available to the submitted module.
    include = re.compile(r'(?m)^[ \t]*`include[ \t]+"riscv_defs\.v"[ \t]*$')
    if not header:
        text = include.sub('', text)
    text = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"', '', text, flags=re.S)
    if re.search(r'`\s*(?:include|line)\b', text):
        raise ValueError('The submitted module may include only its riscv_defs.v')


def riscv_header_witness(root, row, candidate, folder, iverilog, pyslang_path):
    definition = row['divider_replay'] if 'divider_replay' in row else row['multiplier_replay']
    bench = artifacts.verify_asset(root, definition['bench'])
    expected = json.loads(artifacts.verify_asset(root, definition['observations']).read_text())
    work = folder / 'candidate_header_replay'
    work.mkdir()
    compiler = Path(shutil.which(iverilog) or iverilog).resolve(strict=True)
    image = work / 'test.vvp'
    commands = [
        [str(compiler), '-g2012', '-s', 'test', '-o', str(image), str(candidate), str(bench)],
        [str(compiler.with_name('vvp')), str(image)],
    ]
    (work / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
    for label, command in zip(('compile', 'simulate'), commands, strict=True):
        execution = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=30)
        (work / (label + '.log')).write_text(execution.stdout + execution.stderr)
        if execution.returncode:
            raise ValueError('The candidate header replay did not complete')
    samples = [line.split()[1:] for line in execution.stdout.splitlines() if line.startswith('VALUE ')]
    if len(samples) != len(expected) or [time for time, _ in samples] != list(expected):
        raise ValueError('The submitted module changed the replay sample schedule')
    for time, observed in samples:
        if (re.fullmatch(r'[0-9a-fA-F]{8}', observed) and re.fullmatch(r'[0-9a-fA-F]{8}', expected[time])
                and int(observed, 16) != int(expected[time], 16)):
            validate_riscv_interface(root, row, candidate, work, pyslang_path)
            return {'time_ps': int(time), 'port': definition.get('port', 'writeback_value_o'),
                    'reference': expected[time], 'candidate': observed}
    return None


def validate_riscv_interface(root, row, candidate, work, pyslang_path):
    package = artifacts.safe_path(root, row['package'])
    vendor = Path(pyslang_path) if pyslang_path else root / 'common/tools/vendor/pyslang'
    command = [sys.executable, '-B', '-c', '''
import json
from pathlib import Path
import sys

package, candidate, vendor = map(Path, sys.argv[1:])
sys.path.insert(0, str(package.parent))
from project_interfaces import interface_signature

meta = json.loads(package.read_text())
reference = package.with_name('reference.v').read_text()
expected = interface_signature(reference, meta, vendor)
actual = interface_signature(candidate.read_text(), meta, vendor, submitted=True)
if expected != actual:
    raise ValueError('The candidate changed the original typed interface')
''', str(package), str(candidate), str(vendor)]
    proc = subprocess.run(command, cwd=work, capture_output=True, timeout=30)
    (work / 'interface.log').write_bytes(proc.stdout + proc.stderr)
    if proc.returncode:
        raise ValueError('The header witness requires the original multiplier interface')


def wrap_profile(root, profile, submission, path):
    if 'wrapper' not in profile:
        return submission
    wrapper = artifacts.verify_asset(root, profile['wrapper']).read_bytes()
    path.write_bytes(submission.read_bytes() + b'\n' + wrapper)
    return path


def run_proof(root, package_path, candidate, work, yosys, timeout, *, identity=None,
              iverilog=None, slang_plugin=None, pyslang_path=None):
    staged = artifacts.stage_package(root, package_path, 'open_source', 'submission', work, candidate, identity)
    package = artifacts.load_package(root, package_path)
    command = list(staged['commands'][0])
    if command[0] == 'yosys':
        command[0] = yosys
    else:
        command[0] = sys.executable
        command += ['--yosys', yosys, '--timeout', str(timeout)]
        if (package['mode'] in ('early_mips_combinational', 'timed_mips_hazard', 'single_cycle_controlpath', 'schoolmips_alu', 'schoolmips_register_file', 'cia_project', 'mips_project_bus', 'pit_bypass', 'single_cycle_regfile', 'single_cycle_datapath', 'pcie_dma_write_project', 'i2c_master_project', 'i2c_axil_project', 'i2c_wrapper_project', 'turbo8051_control', 'adi_dmac_data_path')
                or (identity and identity.get('point_id') in PIT_CONTROL_POINTS | SHARED_BUS_PROFILE_POINTS | EVENSGN_LATCH_POINTS | DES_TOP_POINTS | FAST_AES_POINTS | TRACE_PROJECT_POINTS | TIMED_CIPHER_POINTS | VEER_FIRMWARE_POINTS | ULTRAEMBEDDED_CPU_POINTS | CROSSBAR_PROFILE_POINTS | {
                    AES_KEY_SCHEDULE_POINT,
                    FTDI_ASYNC_FIFO_POINT, UART_RX_POINT, UART_TX_POINT, UART_PARENT_POINT,
                    I2C_TO_WB_INTERFACE_POINT, I2C_BYTE_CONTROLLER_POINT, DES_ROUND_POINT,
                    SPI_CONTROLLER_POINT, MC_TIMING_POINT,
                })):
            command += ['--iverilog', iverilog or 'iverilog']
        if package['mode'] in ('aes_mixcolumns_project', 'pcie_dma_write_project', 'project_event_profile', 'cordic_signed_shifter', 'schoolmips_alu', 'pit_bypass', 'i2c_master_project', 'i2c_axil_project', 'i2c_wrapper_project', 'vhdl_fpu_leaf'):
            plugin = slang_plugin or os.environ.get('RTL_BENCHLS_SLANG_PLUGIN') or (
                root / 'common/tools/vendor/yosys_slang_20261014/build/slang.so')
            command += ['--slang-plugin', str(Path(plugin).resolve())]
        if package['mode'] in ('cordic_signed_shifter', 'schoolmips_alu', 'mips_project_bus', 'turbo8051_arithmetic',
                               'turbo8051_control'):
            command += ['--pyslang-path', str(Path(pyslang_path or root / 'common/tools/vendor/pyslang').resolve())]
        if package['mode'] == 'pcie_dma_read_event':
            vendor = root / 'common/tools/vendor'
            plugin = slang_plugin or os.environ.get('RTL_BENCHLS_SLANG_PLUGIN') or (
                vendor / 'yosys_slang_20261014/build/slang.so')
            command += ['--iverilog', iverilog, '--slang-plugin', str(Path(plugin).resolve())]
            if pyslang_path or (vendor / 'pyslang').is_dir():
                command += ['--pyslang-path', str(Path(pyslang_path or vendor / 'pyslang').resolve())]
    (work / 'command.json').write_text(json.dumps(command, indent=2) + '\n')
    stages = 8 if package['mode'] == 'pcie_dma_read_event' else 4
    if package['mode'] == 'project_event_profile':
        stages *= max(1, len(package['contract'].get('active_profiles', {})))
    completed = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=timeout * stages + 60)
    log = completed.stdout + completed.stderr
    (work / 'runner.log').write_text(log)
    if package['mode'] == 'combinational':
        passed = completed.returncode == 0 and 'SAT proof finished - no model found: SUCCESS!' in log
        failed = ('SAT proof finished - model found: FAIL!' in log and (work / 'witness.json').is_file())
    else:
        raw = json.loads((work / 'proof_result/result.json').read_text())
        passed = raw['equivalent'] is True and raw['startup_checked'] is True
        failed = raw['counterexample'] is True
    return 'equivalent' if passed else 'non_equivalent' if failed else 'hold'


def evaluate_profiles(root, profiles, candidate, output, yosys, timeout):
    results = []
    for profile in profiles:
        label, fields = profile_identity(profile)
        working_rtl = wrap_profile(root, profile, candidate, output / f'{label}.v')
        status = run_proof(root, profile['package'], working_rtl, output / f'proof_{label}', yosys, timeout)
        results.append({**fields, 'status': status, 'package_sha256': Path(profile['package']).stem})
    statuses = {item['status'] for item in results}
    status = ('non_equivalent' if 'non_equivalent' in statuses else 'hold' if 'hold' in statuses else 'equivalent')
    return status, results


def profile_identity(profile):
    if 'width' in profile:
        return f"width_{profile['width']}", {'width': profile['width']}
    return profile['id'], {'id': profile['id'], 'parameters': profile['parameters']}


def bind_active_module_parameters(folder, parameters):
    """Apply the actual project parameters to a fresh staged donor evaluator."""
    descriptor = folder / 'package.json'
    package = json.loads(descriptor.read_text())
    supported = {
        ('2.2-00083', 'sdrc_req_gen'): SDRC_REQUEST_PARAMETERS,
        ('3.2c-00153', 'pit_prescale'): PIT_PRESCALE_DEFAULT_PARAMETERS,
    }
    expected = supported.get((package['browser_id'], package['top']))
    if expected is None or parameters != expected:
        raise ValueError('Unsupported active module parameter profile')
    options = ''.join(f' -G {name}={value}' for name, value in expected.items())
    lowering_marker = ' --no-synthesis-define --ignore-assertions'
    edits = {'module_sequential.py': (lowering_marker, options + lowering_marker)}
    if package['top'] == 'pit_prescale':
        # The project explicitly sets every parameter on every instance. Apply
        # those settings in the typed frontend as well as the proof frontend.
        overrides = [f'{name}={value}' for name, value in expected.items()]
        for name, options_name in (
            ('module_formal_core.py', 'compilation_options'),
            ('project_repair.py', 'options'),
        ):
            marker = f"    {options_name}.topModules = {{package['top']}}\n"
            edits[name] = (marker, marker + f'    {options_name}.paramOverrides = {overrides!r}\n')
    for name, (marker, replacement) in edits.items():
        path = folder / name
        original = path.read_text()
        binding = package['files'][name]
        if artifacts.digest(path) != binding['sha256'] or path.stat().st_size != binding['size']:
            raise ValueError('The archived source frontend changed')
        if original.count(marker) != 1:
            raise ValueError('The archived source frontend command is ambiguous')
        path.write_text(original.replace(marker, replacement, 1))
        package['files'][name] = {'sha256': artifacts.digest(path), 'size': path.stat().st_size}
    package['scope']['active_project_parameters'] = parameters
    descriptor.write_text(json.dumps(package, indent=2) + '\n')
    return artifacts.digest(descriptor)


def stage_module_donor(root, row, backend, control, output, submission, identity):
    if (row.get('default_module_package') == row['package']
            and row['package'] == f'benchmark/evaluation/module_formal/packages/{PIT_DEFAULT_PACKAGE}/package.json'):
        row = {**row, 'active_module_parameters': PIT_PRESCALE_DEFAULT_PARAMETERS,
               'active_module_package_sha256': PIT_CONFIGURED_DEFAULT}
    staged = artifacts.stage_package(root, row['package'], backend, control, output, submission)
    staged['donor'] = {name: staged[name] for name in ('task_id', 'case_id')}
    if parameters := row.get('active_module_parameters'):
        staged['donor']['package_sha256'] = staged['package_sha256']
        staged_hash = bind_active_module_parameters(output / 'evaluator', parameters)
        if staged_hash != row['active_module_package_sha256']:
            raise ValueError('The staged active request profile differs from its qualified evaluator')
        staged['active_module_parameters'] = parameters
        staged['package_sha256'] = staged_hash
        descriptor = output / 'evaluator/package.json'
        staged['contract'] = json.loads(descriptor.read_text())['scope']
    staged.update(identity)
    (output / 'evaluation.json').write_text(json.dumps(staged, indent=2) + '\n')
    return staged


def score_module_donor(root, row, candidate, work, yosys, timeout, slang_plugin, pyslang_path,
                       iverilog='iverilog'):
    identity = {'task_id': row['task_id'], 'case_id': row['case_id'], 'point_id': row['fixed_point_id']}
    staged = stage_module_donor(root, row, 'open_source', 'submission', work, candidate, identity)
    vendor = root / 'common/tools/vendor'
    plugin = slang_plugin or os.environ.get('RTL_BENCHLS_SLANG_PLUGIN')
    plugin = Path(plugin) if plugin else vendor / 'yosys_slang_20261014/build/slang.so'
    if not plugin.is_file():
        raise ValueError('A built Slang plugin is required for the standalone module proof')
    pyslang = Path(pyslang_path) if pyslang_path else vendor / 'pyslang'
    argv = [sys.executable, '-B', 'evaluator/module_formal.py', '--submission', 'submission.v',
            '--backend', 'open_source', '--output', 'result', '--yosys', yosys,
            '--slang-plugin', str(plugin.resolve()), '--timeout', str(timeout)]
    if pyslang_path or pyslang.is_dir():
        argv += ['--pyslang-path', str(pyslang.resolve())]
    aes_key_donor = (row.get('fixed_point_id') == 'shared-00024/formal/aes_key_mem'
                     and staged['donor'] == {'task_id': '2.1', 'case_id': 't2.1.aes_key_mem.block_f55977a68212bc23'})
    if row.get('fixed_source_completion') or aes_key_donor:
        argv += ['--iverilog', str(iverilog)]
    (work / 'command.json').write_text(json.dumps(argv, indent=2) + '\n')
    completed = subprocess.run(argv, cwd=work, capture_output=True, text=True, timeout=timeout * 8 + 60)
    (work / 'runner.log').write_text(completed.stdout + completed.stderr)
    result = json.loads((work / 'result/result.json').read_text())
    submitted = result.get('submitted_file_sha256', result.get('submission_sha256'))
    if (result['package_sha256'] != staged['package_sha256']
            or submitted != artifacts.digest(candidate)):
        raise ValueError('The standalone module scored a different package or candidate')
    verdict = result.get('behavior_preservation')
    expected = {'equivalent': (0, 1), 'non_equivalent': (1, 0)}.get(verdict)
    reported_status = result.get('status')
    if aes_key_donor and reported_status is None:
        bound = result.get('source_binding', {})
        if (result.get('schema') != 'rtl_benchls.module_score.v1'
                or result.get('backend') != 'open_source'
                or any(result.get(name) != value for name, value in staged['donor'].items())
                or bound.get('input_sha256') != submitted
                or not re.fullmatch(r'[a-f0-9]{64}', bound.get('complete_program_sha256', ''))):
            raise ValueError(result.get('reason', 'The AES key-memory evaluator did not bind the completed source'))
        reported_status = 'scored'
    if reported_status != 'scored' or expected != (completed.returncode, result['benchmark_score']):
        return 'hold'
    return verdict


def evaluate(root, selected, submission, output, yosys, iverilog, timeout, *,
             slang_plugin=None, pyslang_path=None):
    if output.exists():
        raise ValueError('Use a fresh output directory to preserve previous scores')
    if not yosys or not iverilog:
        raise ValueError('Yosys and Icarus Verilog are required')
    output.mkdir(parents=True)
    records = []
    for row in selected:
        folder = artifacts.safe_path(output, row['id'])
        folder.mkdir()
        path = Path(row['package'])
        package_sha256 = path.parent.name if row.get('module_donor') else path.stem
        package_sha256 = row.get('active_module_package_sha256', package_sha256)
        record = {'id': row.get('fixed_point_id', row['id']), 'module': row['module'], 'passed': False,
                  'status': 'hold', 'package_sha256': package_sha256}
        try:
            profiles = row.get('parameter_profiles')
            profile = row.get('active_profile')
            if row.get('module_donor'):
                witness = None
                header = row.get('candidate_header')
                if row.get('candidate_header'):
                    candidate, hashes = preprocess(root, row, submission, folder, iverilog)
                    header_changed = hashes[header] != row['header_files'][0]['sha256']
                    if header_changed:
                        witness = riscv_header_witness(root, row, candidate, folder, iverilog, pyslang_path)
                else:
                    relative = row['project_rtl_path']
                    candidate = artifacts.safe_path(submission, relative)
                    hashes = {relative: artifacts.digest(candidate)}
                if witness:
                    record['public_counterexample'] = witness
                    status = 'non_equivalent'
                else:
                    status = score_module_donor(root, row, candidate, folder / 'proof', yosys,
                                                timeout, slang_plugin, pyslang_path, iverilog)
            else:
                candidate, hashes = preprocess(root, row, submission, folder, iverilog)
                if profiles:
                    status, record['parameter_profiles'] = evaluate_profiles(root, profiles, candidate, folder, yosys, timeout)
                elif profile:
                    wrapped = wrap_profile(root, profile, candidate, folder / 'active_profile.v')
                    status = run_proof(root, profile['package'], wrapped, folder / 'proof', yosys, timeout)
                    record['package_sha256'] = Path(profile['package']).stem
                else:
                    identity = {'task_id': row['task_id'], 'case_id': row['case_id'],
                                'point_id': row.get('fixed_point_id', row['id'])}
                    status = run_proof(root, row['package'], candidate, folder / 'proof', yosys, timeout,
                                       identity=identity, iverilog=iverilog, slang_plugin=slang_plugin,
                                       pyslang_path=pyslang_path)
            if donor := row.get('default_module_package'):
                original_submission = artifacts.safe_path(submission, row['project_rtl_path'])
                default = score_module_donor(root, {**row, 'package': donor}, original_submission,
                                             folder / 'default', yosys, timeout, slang_plugin, pyslang_path, iverilog)
                record['profile_verdicts'] = {'default': default, 'configured': status}
                if 'non_equivalent' in (default, status):
                    status = 'non_equivalent'
                elif default != 'equivalent' or status != 'equivalent':
                    status = 'hold'
            record.update(passed=status == 'equivalent', submission_sha256=hashes, status=status)
            if status == 'hold':
                record['hold'] = 'Proof inconclusive; inspect the preserved tool log'
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            record['hold'] = str(error)
        records.append(record)
    result = {'schema': 'rtl_benchls.additional_project_formal_score.v1',
              'version': ('fixed_formal_points_v1' if all('fixed_point_id' in row for row in selected)
                          else 'additional_formal_points_v1'), 'points': records,
              'total_points': len(records), 'passed_points': sum(row['passed'] for row in records),
              'held_points': sum(row['status'] == 'hold' for row in records),
              'historical_denominators_changed': False}
    result['score'] = (None if result['held_points']
                       else result['passed_points'] / result['total_points'])
    (output / 'score.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def stage_point(root, row, backend, control, output, submission, identity, *, iverilog='iverilog'):
    if (row.get('adi_dmac_header') or row.get('decoder_header')) and control == 'submission':
        if submission is None:
            raise ValueError('The project submission is required for header-aware staging')
        with TemporaryDirectory() as directory:
            candidate, hashes = preprocess(root, row, submission, Path(directory), iverilog)
            staged = artifacts.stage_package(root, row['package'], backend, control, output, candidate, identity)
        staged['project_submission_sha256'] = hashes
        (output / 'evaluation.json').write_text(json.dumps(staged, indent=2) + '\n')
        return staged
    if donor := row.get('default_module_package'):
        if submission and submission.is_dir():
            submission = artifacts.safe_path(submission, row['project_rtl_path'])
        output.mkdir()
        default = stage_module_donor(root, {**row, 'package': donor}, backend, control,
                                     output / 'default', submission, identity)
        configured = artifacts.stage_package(root, row['package'], backend, control,
                                             output / 'configured', submission, identity)
        staged = {**identity, 'profiles': {'default': default, 'configured': configured}}
        (output / 'evaluation.json').write_text(json.dumps(staged, indent=2) + '\n')
        return staged
    if row.get('joined_project_sources') and control == 'submission':
        if submission is None or not submission.is_dir():
            raise ValueError('Stage this point from its submitted project directory')
        with TemporaryDirectory() as directory:
            candidate, hashes = preprocess(root, row, submission, Path(directory), iverilog)
            staged = artifacts.stage_package(root, row['package'], backend, control, output, candidate, identity)
        staged['project_submission_sha256'] = hashes
        (output / 'evaluation.json').write_text(json.dumps(staged, indent=2) + '\n')
        return staged
    if row.get('module_donor'):
        if control == 'submission' and 'divider_replay' in row:
            if not submission or not submission.is_dir():
                raise ValueError('Stage the Round-trip divider from its submitted project directory')
            if not iverilog:
                raise ValueError('Icarus Verilog is required to stage the submitted divider header')
            with TemporaryDirectory(prefix='rtlbench-divider-stage-') as temporary:
                compiled, hashes = preprocess(root, row, submission, Path(temporary), iverilog)
                staged = stage_module_donor(root, row, backend, control, output, compiled, identity)
            staged['project_submission_sha256'] = hashes
            (output / 'evaluation.json').write_text(json.dumps(staged, indent=2) + '\n')
            return staged
        if submission and row['module'] == 'riscv_divider' and submission.is_dir():
            submission = artifacts.safe_path(submission, row['project_rtl_path'])
        return stage_module_donor(root, row, backend, control, output, submission, identity)
    profiles = row.get('parameter_profiles')
    profile = row.get('active_profile')
    if profile:
        if control == 'submission' and submission is not None:
            with TemporaryDirectory() as directory:
                wrapped = wrap_profile(root, profile, submission, Path(directory) / 'active_profile.v')
                return artifacts.stage_package(root, profile['package'], backend, control, output, wrapped, identity)
        return artifacts.stage_package(root, profile['package'], backend, control, output, submission, identity)
    if not profiles:
        return artifacts.stage_package(root, row['package'], backend, control, output, submission, identity)
    output.mkdir()
    staged = []
    for profile in profiles:
        label, fields = profile_identity(profile)
        rtl = None
        if control == 'submission' and submission is not None:
            rtl = wrap_profile(root, profile, submission, output / f'{label}.v')
        manifest = artifacts.stage_package(root, profile['package'], backend, control,
                                           output / label, rtl, identity)
        staged.append({**fields, 'stage': manifest})
    return {'profiles': staged, **identity}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixed', action='store_true', help='Use the audited fixed-scope formal project points')
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('check')
    for action in ('stage', 'evaluate'):
        child = commands.add_parser(action)
        child.add_argument('--task', choices=('1.2', '1.4'), required=True)
        child.add_argument('--case', required=True)
        child.add_argument('--point')
        child.add_argument('--output', type=Path, required=True)
        if action == 'stage':
            child.add_argument('--backend', choices=('open_source', 'commercial'), required=True)
            child.add_argument('--control', choices=('positive', 'negative', 'submission'), required=True)
            child.add_argument('--submission', type=Path, help='Candidate RTL, or the submitted project directory for points with source dependencies')
            child.add_argument('--iverilog', default=shutil.which('iverilog'))
        else:
            child.add_argument('--submission', type=Path, required=True, help='Project root containing its RTL paths')
            child.add_argument('--yosys', default=shutil.which('yosys'))
            child.add_argument('--iverilog', default=shutil.which('iverilog'))
            child.add_argument('--slang-plugin', type=Path)
            child.add_argument('--pyslang-path', type=Path)
            child.add_argument('--timeout', type=int, default=120)
    args = parser.parse_args()
    try:
        if args.action == 'check':
            result = validate(ROOT)
            if args.fixed:
                fixed = fixed_bindings(ROOT)
                result.update(fixed_formal_points=len({row['fixed_point_id'] for row in fixed}),
                              fixed_formal_mode_bindings=len(fixed))
        else:
            if args.fixed:
                selected = [row for row in fixed_bindings(ROOT)
                            if (row['task_id'], row['case_id']) == (args.task, args.case)]
                if not selected:
                    raise ValueError('This case has no audited fixed formal project testpoints')
            else:
                selected = points(ROOT, args.task, args.case)
            if args.point:
                selected = [row for row in selected if row.get('fixed_point_id', row['id']) == args.point]
                if not selected:
                    raise ValueError('Unknown project testpoint')
            if args.action == 'stage':
                if len(selected) != 1:
                    raise ValueError('Select one testpoint with --point')
                row, = selected
                identity = {'task_id': args.task, 'case_id': args.case, 'point_id': row.get('fixed_point_id', row['id'])}
                result = stage_point(ROOT, row, args.backend, args.control, args.output.resolve(), args.submission,
                                     identity, iverilog=args.iverilog)
            else:
                result = evaluate(ROOT, selected, args.submission.resolve(), args.output.resolve(),
                                  args.yosys, args.iverilog, args.timeout,
                                  slang_plugin=args.slang_plugin, pyslang_path=args.pyslang_path)
        print(json.dumps(result, indent=2))
        return 0 if args.action != 'evaluate' or result['passed_points'] == result['total_points'] else 1
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, 'Project point evaluation failed: ' + str(error) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
