import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from c900.cpu.z8001 import Z8001


def test_ld_imm():
    c = Z8001()
    c.mem[0] = 0x21; c.mem[1] = 0x00; c.mem[2] = 0x12; c.mem[3] = 0x34
    c.pc = 0
    c.step()
    assert c.rw(0) == 0x1234


def test_add():
    c = Z8001()
    # LD R0,#5 ; LD R1,#7 ; ADD R0,R1
    c.mem[0] = 0x21; c.mem[1] = 0x00; c.mem[2] = 0x00; c.mem[3] = 0x05
    c.mem[4] = 0x21; c.mem[5] = 0x01; c.mem[6] = 0x00; c.mem[7] = 0x07
    c.mem[8] = 0x81; c.mem[9] = 0x10  # ADD R0,R1 (0x81 0x10? opcode 0x81, src R1, dst R0)
    c.pc = 0
    c.step(); c.step(); c.step()
    assert c.rw(0) == 12, c.rw(0)