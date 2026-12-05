// JSNES 3.1.0 audio processing unit. Apache-2.0. See jsnes-LICENSE.txt.

// ../../../../private/tmp/mariolab-jsnes/package/src/utils.js
function fromJSON(obj, state) {
  const props = obj.constructor.JSON_PROPERTIES;
  for (let i = 0; i < props.length; i++) {
    const prop = props[i];
    const current = obj[prop];
    const value = state[prop];
    if (ArrayBuffer.isView(current) && Array.isArray(value)) {
      current.set(value);
    } else {
      obj[prop] = value;
    }
  }
}
function toJSON(obj) {
  const state = {};
  const props = obj.constructor.JSON_PROPERTIES;
  for (let i = 0; i < props.length; i++) {
    const prop = props[i];
    const value = obj[prop];
    state[prop] = ArrayBuffer.isView(value) ? Array.from(value) : value;
  }
  return state;
}

// ../../../../private/tmp/mariolab-jsnes/package/src/cpu.js
var ADDR_ZP = 0;
var ADDR_REL = 1;
var ADDR_IMP = 2;
var ADDR_ABS = 3;
var ADDR_ACC = 4;
var ADDR_IMM = 5;
var ADDR_ZPX = 6;
var ADDR_ZPY = 7;
var ADDR_ABSX = 8;
var ADDR_ABSY = 9;
var ADDR_PREIDXIND = 10;
var ADDR_POSTIDXIND = 11;
var ADDR_INDABS = 12;
var INS_ADC = 0;
var INS_AND = 1;
var INS_ASL = 2;
var INS_BCC = 3;
var INS_BCS = 4;
var INS_BEQ = 5;
var INS_BIT = 6;
var INS_BMI = 7;
var INS_BNE = 8;
var INS_BPL = 9;
var INS_BRK = 10;
var INS_BVC = 11;
var INS_BVS = 12;
var INS_CLC = 13;
var INS_CLD = 14;
var INS_CLI = 15;
var INS_CLV = 16;
var INS_CMP = 17;
var INS_CPX = 18;
var INS_CPY = 19;
var INS_DEC = 20;
var INS_DEX = 21;
var INS_DEY = 22;
var INS_EOR = 23;
var INS_INC = 24;
var INS_INX = 25;
var INS_INY = 26;
var INS_JMP = 27;
var INS_JSR = 28;
var INS_LDA = 29;
var INS_LDX = 30;
var INS_LDY = 31;
var INS_LSR = 32;
var INS_NOP = 33;
var INS_ORA = 34;
var INS_PHA = 35;
var INS_PHP = 36;
var INS_PLA = 37;
var INS_PLP = 38;
var INS_ROL = 39;
var INS_ROR = 40;
var INS_RTI = 41;
var INS_RTS = 42;
var INS_SBC = 43;
var INS_SEC = 44;
var INS_SED = 45;
var INS_SEI = 46;
var INS_STA = 47;
var INS_STX = 48;
var INS_STY = 49;
var INS_TAX = 50;
var INS_TAY = 51;
var INS_TSX = 52;
var INS_TXA = 53;
var INS_TXS = 54;
var INS_TYA = 55;
var INS_ALR = 56;
var INS_ANC = 57;
var INS_ARR = 58;
var INS_AXS = 59;
var INS_LAX = 60;
var INS_SAX = 61;
var INS_DCP = 62;
var INS_ISC = 63;
var INS_RLA = 64;
var INS_RRA = 65;
var INS_SLO = 66;
var INS_SRE = 67;
var INS_SKB = 68;
var INS_IGN = 69;
var INS_SHA = 71;
var INS_SHS = 72;
var INS_SHY = 73;
var INS_SHX = 74;
var INS_LAE = 75;
var INS_ANE = 76;
var INS_LXA = 77;
var OPCODE_TABLE = {
  // ADC — Add with carry
  105: { ins: INS_ADC, mode: ADDR_IMM, size: 2, cycles: 2 },
  101: { ins: INS_ADC, mode: ADDR_ZP, size: 2, cycles: 3 },
  117: { ins: INS_ADC, mode: ADDR_ZPX, size: 2, cycles: 4 },
  109: { ins: INS_ADC, mode: ADDR_ABS, size: 3, cycles: 4 },
  125: { ins: INS_ADC, mode: ADDR_ABSX, size: 3, cycles: 4 },
  121: { ins: INS_ADC, mode: ADDR_ABSY, size: 3, cycles: 4 },
  97: { ins: INS_ADC, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  113: { ins: INS_ADC, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // AND — Bitwise AND with accumulator
  41: { ins: INS_AND, mode: ADDR_IMM, size: 2, cycles: 2 },
  37: { ins: INS_AND, mode: ADDR_ZP, size: 2, cycles: 3 },
  53: { ins: INS_AND, mode: ADDR_ZPX, size: 2, cycles: 4 },
  45: { ins: INS_AND, mode: ADDR_ABS, size: 3, cycles: 4 },
  61: { ins: INS_AND, mode: ADDR_ABSX, size: 3, cycles: 4 },
  57: { ins: INS_AND, mode: ADDR_ABSY, size: 3, cycles: 4 },
  33: { ins: INS_AND, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  49: { ins: INS_AND, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // ASL — Arithmetic shift left
  10: { ins: INS_ASL, mode: ADDR_ACC, size: 1, cycles: 2 },
  6: { ins: INS_ASL, mode: ADDR_ZP, size: 2, cycles: 5 },
  22: { ins: INS_ASL, mode: ADDR_ZPX, size: 2, cycles: 6 },
  14: { ins: INS_ASL, mode: ADDR_ABS, size: 3, cycles: 6 },
  30: { ins: INS_ASL, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // Branches — each tests a status flag and jumps relative to PC if it matches
  144: { ins: INS_BCC, mode: ADDR_REL, size: 2, cycles: 2 },
  176: { ins: INS_BCS, mode: ADDR_REL, size: 2, cycles: 2 },
  240: { ins: INS_BEQ, mode: ADDR_REL, size: 2, cycles: 2 },
  48: { ins: INS_BMI, mode: ADDR_REL, size: 2, cycles: 2 },
  208: { ins: INS_BNE, mode: ADDR_REL, size: 2, cycles: 2 },
  16: { ins: INS_BPL, mode: ADDR_REL, size: 2, cycles: 2 },
  80: { ins: INS_BVC, mode: ADDR_REL, size: 2, cycles: 2 },
  112: { ins: INS_BVS, mode: ADDR_REL, size: 2, cycles: 2 },
  // BIT — Test bits in memory against accumulator
  36: { ins: INS_BIT, mode: ADDR_ZP, size: 2, cycles: 3 },
  44: { ins: INS_BIT, mode: ADDR_ABS, size: 3, cycles: 4 },
  // BRK — Software interrupt
  0: { ins: INS_BRK, mode: ADDR_IMP, size: 1, cycles: 7 },
  // Flag clears
  24: { ins: INS_CLC, mode: ADDR_IMP, size: 1, cycles: 2 },
  216: { ins: INS_CLD, mode: ADDR_IMP, size: 1, cycles: 2 },
  88: { ins: INS_CLI, mode: ADDR_IMP, size: 1, cycles: 2 },
  184: { ins: INS_CLV, mode: ADDR_IMP, size: 1, cycles: 2 },
  // CMP — Compare memory with accumulator (sets flags only)
  201: { ins: INS_CMP, mode: ADDR_IMM, size: 2, cycles: 2 },
  197: { ins: INS_CMP, mode: ADDR_ZP, size: 2, cycles: 3 },
  213: { ins: INS_CMP, mode: ADDR_ZPX, size: 2, cycles: 4 },
  205: { ins: INS_CMP, mode: ADDR_ABS, size: 3, cycles: 4 },
  221: { ins: INS_CMP, mode: ADDR_ABSX, size: 3, cycles: 4 },
  217: { ins: INS_CMP, mode: ADDR_ABSY, size: 3, cycles: 4 },
  193: { ins: INS_CMP, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  209: { ins: INS_CMP, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // CPX — Compare memory with X
  224: { ins: INS_CPX, mode: ADDR_IMM, size: 2, cycles: 2 },
  228: { ins: INS_CPX, mode: ADDR_ZP, size: 2, cycles: 3 },
  236: { ins: INS_CPX, mode: ADDR_ABS, size: 3, cycles: 4 },
  // CPY — Compare memory with Y
  192: { ins: INS_CPY, mode: ADDR_IMM, size: 2, cycles: 2 },
  196: { ins: INS_CPY, mode: ADDR_ZP, size: 2, cycles: 3 },
  204: { ins: INS_CPY, mode: ADDR_ABS, size: 3, cycles: 4 },
  // DEC — Decrement memory by one
  198: { ins: INS_DEC, mode: ADDR_ZP, size: 2, cycles: 5 },
  214: { ins: INS_DEC, mode: ADDR_ZPX, size: 2, cycles: 6 },
  206: { ins: INS_DEC, mode: ADDR_ABS, size: 3, cycles: 6 },
  222: { ins: INS_DEC, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // DEX / DEY — Decrement X / Y by one
  202: { ins: INS_DEX, mode: ADDR_IMP, size: 1, cycles: 2 },
  136: { ins: INS_DEY, mode: ADDR_IMP, size: 1, cycles: 2 },
  // EOR — Bitwise exclusive-OR with accumulator
  73: { ins: INS_EOR, mode: ADDR_IMM, size: 2, cycles: 2 },
  69: { ins: INS_EOR, mode: ADDR_ZP, size: 2, cycles: 3 },
  85: { ins: INS_EOR, mode: ADDR_ZPX, size: 2, cycles: 4 },
  77: { ins: INS_EOR, mode: ADDR_ABS, size: 3, cycles: 4 },
  93: { ins: INS_EOR, mode: ADDR_ABSX, size: 3, cycles: 4 },
  89: { ins: INS_EOR, mode: ADDR_ABSY, size: 3, cycles: 4 },
  65: { ins: INS_EOR, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  81: { ins: INS_EOR, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // INC — Increment memory by one
  230: { ins: INS_INC, mode: ADDR_ZP, size: 2, cycles: 5 },
  246: { ins: INS_INC, mode: ADDR_ZPX, size: 2, cycles: 6 },
  238: { ins: INS_INC, mode: ADDR_ABS, size: 3, cycles: 6 },
  254: { ins: INS_INC, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // INX / INY — Increment X / Y by one
  232: { ins: INS_INX, mode: ADDR_IMP, size: 1, cycles: 2 },
  200: { ins: INS_INY, mode: ADDR_IMP, size: 1, cycles: 2 },
  // JMP — Unconditional jump (absolute or via indirect pointer)
  76: { ins: INS_JMP, mode: ADDR_ABS, size: 3, cycles: 3 },
  108: { ins: INS_JMP, mode: ADDR_INDABS, size: 3, cycles: 5 },
  // JSR — Jump to subroutine (pushes return address first)
  32: { ins: INS_JSR, mode: ADDR_ABS, size: 3, cycles: 6 },
  // LDA — Load accumulator from memory
  169: { ins: INS_LDA, mode: ADDR_IMM, size: 2, cycles: 2 },
  165: { ins: INS_LDA, mode: ADDR_ZP, size: 2, cycles: 3 },
  181: { ins: INS_LDA, mode: ADDR_ZPX, size: 2, cycles: 4 },
  173: { ins: INS_LDA, mode: ADDR_ABS, size: 3, cycles: 4 },
  189: { ins: INS_LDA, mode: ADDR_ABSX, size: 3, cycles: 4 },
  185: { ins: INS_LDA, mode: ADDR_ABSY, size: 3, cycles: 4 },
  161: { ins: INS_LDA, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  177: { ins: INS_LDA, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // LDX — Load X from memory
  162: { ins: INS_LDX, mode: ADDR_IMM, size: 2, cycles: 2 },
  166: { ins: INS_LDX, mode: ADDR_ZP, size: 2, cycles: 3 },
  182: { ins: INS_LDX, mode: ADDR_ZPY, size: 2, cycles: 4 },
  174: { ins: INS_LDX, mode: ADDR_ABS, size: 3, cycles: 4 },
  190: { ins: INS_LDX, mode: ADDR_ABSY, size: 3, cycles: 4 },
  // LDY — Load Y from memory
  160: { ins: INS_LDY, mode: ADDR_IMM, size: 2, cycles: 2 },
  164: { ins: INS_LDY, mode: ADDR_ZP, size: 2, cycles: 3 },
  180: { ins: INS_LDY, mode: ADDR_ZPX, size: 2, cycles: 4 },
  172: { ins: INS_LDY, mode: ADDR_ABS, size: 3, cycles: 4 },
  188: { ins: INS_LDY, mode: ADDR_ABSX, size: 3, cycles: 4 },
  // LSR — Logical shift right
  74: { ins: INS_LSR, mode: ADDR_ACC, size: 1, cycles: 2 },
  70: { ins: INS_LSR, mode: ADDR_ZP, size: 2, cycles: 5 },
  86: { ins: INS_LSR, mode: ADDR_ZPX, size: 2, cycles: 6 },
  78: { ins: INS_LSR, mode: ADDR_ABS, size: 3, cycles: 6 },
  94: { ins: INS_LSR, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // NOP — No operation. $EA is the official NOP; the other six bytes are
  // unofficial single-byte NOPs that the 6502's decoder happens to treat
  // identically, and we handle them the same way.
  26: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  58: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  90: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  122: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  218: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  234: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  250: { ins: INS_NOP, mode: ADDR_IMP, size: 1, cycles: 2 },
  // ORA — Bitwise OR with accumulator
  9: { ins: INS_ORA, mode: ADDR_IMM, size: 2, cycles: 2 },
  5: { ins: INS_ORA, mode: ADDR_ZP, size: 2, cycles: 3 },
  21: { ins: INS_ORA, mode: ADDR_ZPX, size: 2, cycles: 4 },
  13: { ins: INS_ORA, mode: ADDR_ABS, size: 3, cycles: 4 },
  29: { ins: INS_ORA, mode: ADDR_ABSX, size: 3, cycles: 4 },
  25: { ins: INS_ORA, mode: ADDR_ABSY, size: 3, cycles: 4 },
  1: { ins: INS_ORA, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  17: { ins: INS_ORA, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // Stack pushes/pulls — PHA/PLA move the accumulator, PHP/PLP the status
  // register. The 6502 stack lives in page 1 ($0100-$01FF), with SP as an
  // offset into that page.
  72: { ins: INS_PHA, mode: ADDR_IMP, size: 1, cycles: 3 },
  8: { ins: INS_PHP, mode: ADDR_IMP, size: 1, cycles: 3 },
  104: { ins: INS_PLA, mode: ADDR_IMP, size: 1, cycles: 4 },
  40: { ins: INS_PLP, mode: ADDR_IMP, size: 1, cycles: 4 },
  // ROL — Rotate left through carry
  42: { ins: INS_ROL, mode: ADDR_ACC, size: 1, cycles: 2 },
  38: { ins: INS_ROL, mode: ADDR_ZP, size: 2, cycles: 5 },
  54: { ins: INS_ROL, mode: ADDR_ZPX, size: 2, cycles: 6 },
  46: { ins: INS_ROL, mode: ADDR_ABS, size: 3, cycles: 6 },
  62: { ins: INS_ROL, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // ROR — Rotate right through carry
  106: { ins: INS_ROR, mode: ADDR_ACC, size: 1, cycles: 2 },
  102: { ins: INS_ROR, mode: ADDR_ZP, size: 2, cycles: 5 },
  118: { ins: INS_ROR, mode: ADDR_ZPX, size: 2, cycles: 6 },
  110: { ins: INS_ROR, mode: ADDR_ABS, size: 3, cycles: 6 },
  126: { ins: INS_ROR, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // RTI / RTS — Return from interrupt handler / subroutine
  64: { ins: INS_RTI, mode: ADDR_IMP, size: 1, cycles: 6 },
  96: { ins: INS_RTS, mode: ADDR_IMP, size: 1, cycles: 6 },
  // SBC — Subtract memory from accumulator with borrow.
  // $EB is an unofficial alternate opcode that the 6502's decoder treats
  // identically to the official $E9 (immediate SBC).
  233: { ins: INS_SBC, mode: ADDR_IMM, size: 2, cycles: 2 },
  235: { ins: INS_SBC, mode: ADDR_IMM, size: 2, cycles: 2 },
  229: { ins: INS_SBC, mode: ADDR_ZP, size: 2, cycles: 3 },
  245: { ins: INS_SBC, mode: ADDR_ZPX, size: 2, cycles: 4 },
  237: { ins: INS_SBC, mode: ADDR_ABS, size: 3, cycles: 4 },
  253: { ins: INS_SBC, mode: ADDR_ABSX, size: 3, cycles: 4 },
  249: { ins: INS_SBC, mode: ADDR_ABSY, size: 3, cycles: 4 },
  225: { ins: INS_SBC, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  241: { ins: INS_SBC, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  // Flag sets
  56: { ins: INS_SEC, mode: ADDR_IMP, size: 1, cycles: 2 },
  248: { ins: INS_SED, mode: ADDR_IMP, size: 1, cycles: 2 },
  120: { ins: INS_SEI, mode: ADDR_IMP, size: 1, cycles: 2 },
  // STA — Store accumulator to memory
  133: { ins: INS_STA, mode: ADDR_ZP, size: 2, cycles: 3 },
  149: { ins: INS_STA, mode: ADDR_ZPX, size: 2, cycles: 4 },
  141: { ins: INS_STA, mode: ADDR_ABS, size: 3, cycles: 4 },
  157: { ins: INS_STA, mode: ADDR_ABSX, size: 3, cycles: 5 },
  153: { ins: INS_STA, mode: ADDR_ABSY, size: 3, cycles: 5 },
  129: { ins: INS_STA, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  145: { ins: INS_STA, mode: ADDR_POSTIDXIND, size: 2, cycles: 6 },
  // STX — Store X to memory
  134: { ins: INS_STX, mode: ADDR_ZP, size: 2, cycles: 3 },
  150: { ins: INS_STX, mode: ADDR_ZPY, size: 2, cycles: 4 },
  142: { ins: INS_STX, mode: ADDR_ABS, size: 3, cycles: 4 },
  // STY — Store Y to memory
  132: { ins: INS_STY, mode: ADDR_ZP, size: 2, cycles: 3 },
  148: { ins: INS_STY, mode: ADDR_ZPX, size: 2, cycles: 4 },
  140: { ins: INS_STY, mode: ADDR_ABS, size: 3, cycles: 4 },
  // Register transfers — copy one register to another in a single cycle
  170: { ins: INS_TAX, mode: ADDR_IMP, size: 1, cycles: 2 },
  168: { ins: INS_TAY, mode: ADDR_IMP, size: 1, cycles: 2 },
  186: { ins: INS_TSX, mode: ADDR_IMP, size: 1, cycles: 2 },
  138: { ins: INS_TXA, mode: ADDR_IMP, size: 1, cycles: 2 },
  154: { ins: INS_TXS, mode: ADDR_IMP, size: 1, cycles: 2 },
  152: { ins: INS_TYA, mode: ADDR_IMP, size: 1, cycles: 2 },
  // --- Unofficial opcodes ---
  //
  // These aren't part of the official 6502 spec but fall out of the chip's
  // decoder logic. Nestest and AccuracyCoin exercise them, and a handful
  // of shipped NES games rely on them. See the INS_* comments above for
  // what each one actually computes.
  // ALR (ASR) — AND then LSR
  75: { ins: INS_ALR, mode: ADDR_IMM, size: 2, cycles: 2 },
  // ANC — AND, with carry also set to bit 7 of the result
  11: { ins: INS_ANC, mode: ADDR_IMM, size: 2, cycles: 2 },
  43: { ins: INS_ANC, mode: ADDR_IMM, size: 2, cycles: 2 },
  // ARR — AND then ROR (with quirky N/V/C flag behavior)
  107: { ins: INS_ARR, mode: ADDR_IMM, size: 2, cycles: 2 },
  // AXS (SBX) — X = (A & X) - immediate
  203: { ins: INS_AXS, mode: ADDR_IMM, size: 2, cycles: 2 },
  // LAX — Load A and X simultaneously from memory
  163: { ins: INS_LAX, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  167: { ins: INS_LAX, mode: ADDR_ZP, size: 2, cycles: 3 },
  175: { ins: INS_LAX, mode: ADDR_ABS, size: 3, cycles: 4 },
  179: { ins: INS_LAX, mode: ADDR_POSTIDXIND, size: 2, cycles: 5 },
  183: { ins: INS_LAX, mode: ADDR_ZPY, size: 2, cycles: 4 },
  191: { ins: INS_LAX, mode: ADDR_ABSY, size: 3, cycles: 4 },
  // SAX — Store (A & X) to memory
  131: { ins: INS_SAX, mode: ADDR_PREIDXIND, size: 2, cycles: 6 },
  135: { ins: INS_SAX, mode: ADDR_ZP, size: 2, cycles: 3 },
  143: { ins: INS_SAX, mode: ADDR_ABS, size: 3, cycles: 4 },
  151: { ins: INS_SAX, mode: ADDR_ZPY, size: 2, cycles: 4 },
  // DCP — DEC memory then CMP with A
  195: { ins: INS_DCP, mode: ADDR_PREIDXIND, size: 2, cycles: 8 },
  199: { ins: INS_DCP, mode: ADDR_ZP, size: 2, cycles: 5 },
  207: { ins: INS_DCP, mode: ADDR_ABS, size: 3, cycles: 6 },
  211: { ins: INS_DCP, mode: ADDR_POSTIDXIND, size: 2, cycles: 8 },
  215: { ins: INS_DCP, mode: ADDR_ZPX, size: 2, cycles: 6 },
  219: { ins: INS_DCP, mode: ADDR_ABSY, size: 3, cycles: 7 },
  223: { ins: INS_DCP, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // ISC (ISB) — INC memory then SBC from A
  227: { ins: INS_ISC, mode: ADDR_PREIDXIND, size: 2, cycles: 8 },
  231: { ins: INS_ISC, mode: ADDR_ZP, size: 2, cycles: 5 },
  239: { ins: INS_ISC, mode: ADDR_ABS, size: 3, cycles: 6 },
  243: { ins: INS_ISC, mode: ADDR_POSTIDXIND, size: 2, cycles: 8 },
  247: { ins: INS_ISC, mode: ADDR_ZPX, size: 2, cycles: 6 },
  251: { ins: INS_ISC, mode: ADDR_ABSY, size: 3, cycles: 7 },
  255: { ins: INS_ISC, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // RLA — ROL memory then AND with A
  35: { ins: INS_RLA, mode: ADDR_PREIDXIND, size: 2, cycles: 8 },
  39: { ins: INS_RLA, mode: ADDR_ZP, size: 2, cycles: 5 },
  47: { ins: INS_RLA, mode: ADDR_ABS, size: 3, cycles: 6 },
  51: { ins: INS_RLA, mode: ADDR_POSTIDXIND, size: 2, cycles: 8 },
  55: { ins: INS_RLA, mode: ADDR_ZPX, size: 2, cycles: 6 },
  59: { ins: INS_RLA, mode: ADDR_ABSY, size: 3, cycles: 7 },
  63: { ins: INS_RLA, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // RRA — ROR memory then ADC with A
  99: { ins: INS_RRA, mode: ADDR_PREIDXIND, size: 2, cycles: 8 },
  103: { ins: INS_RRA, mode: ADDR_ZP, size: 2, cycles: 5 },
  111: { ins: INS_RRA, mode: ADDR_ABS, size: 3, cycles: 6 },
  115: { ins: INS_RRA, mode: ADDR_POSTIDXIND, size: 2, cycles: 8 },
  119: { ins: INS_RRA, mode: ADDR_ZPX, size: 2, cycles: 6 },
  123: { ins: INS_RRA, mode: ADDR_ABSY, size: 3, cycles: 7 },
  127: { ins: INS_RRA, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // SLO — ASL memory then ORA with A
  3: { ins: INS_SLO, mode: ADDR_PREIDXIND, size: 2, cycles: 8 },
  7: { ins: INS_SLO, mode: ADDR_ZP, size: 2, cycles: 5 },
  15: { ins: INS_SLO, mode: ADDR_ABS, size: 3, cycles: 6 },
  19: { ins: INS_SLO, mode: ADDR_POSTIDXIND, size: 2, cycles: 8 },
  23: { ins: INS_SLO, mode: ADDR_ZPX, size: 2, cycles: 6 },
  27: { ins: INS_SLO, mode: ADDR_ABSY, size: 3, cycles: 7 },
  31: { ins: INS_SLO, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // SRE — LSR memory then EOR with A
  67: { ins: INS_SRE, mode: ADDR_PREIDXIND, size: 2, cycles: 8 },
  71: { ins: INS_SRE, mode: ADDR_ZP, size: 2, cycles: 5 },
  79: { ins: INS_SRE, mode: ADDR_ABS, size: 3, cycles: 6 },
  83: { ins: INS_SRE, mode: ADDR_POSTIDXIND, size: 2, cycles: 8 },
  87: { ins: INS_SRE, mode: ADDR_ZPX, size: 2, cycles: 6 },
  91: { ins: INS_SRE, mode: ADDR_ABSY, size: 3, cycles: 7 },
  95: { ins: INS_SRE, mode: ADDR_ABSX, size: 3, cycles: 7 },
  // SKB — 2-byte NOP that skips an immediate byte
  128: { ins: INS_SKB, mode: ADDR_IMM, size: 2, cycles: 2 },
  130: { ins: INS_SKB, mode: ADDR_IMM, size: 2, cycles: 2 },
  137: { ins: INS_SKB, mode: ADDR_IMM, size: 2, cycles: 2 },
  194: { ins: INS_SKB, mode: ADDR_IMM, size: 2, cycles: 2 },
  226: { ins: INS_SKB, mode: ADDR_IMM, size: 2, cycles: 2 },
  // IGN — 3-byte NOP that still performs a memory read
  12: { ins: INS_IGN, mode: ADDR_ABS, size: 3, cycles: 4 },
  28: { ins: INS_IGN, mode: ADDR_ABSX, size: 3, cycles: 4 },
  60: { ins: INS_IGN, mode: ADDR_ABSX, size: 3, cycles: 4 },
  92: { ins: INS_IGN, mode: ADDR_ABSX, size: 3, cycles: 4 },
  124: { ins: INS_IGN, mode: ADDR_ABSX, size: 3, cycles: 4 },
  220: { ins: INS_IGN, mode: ADDR_ABSX, size: 3, cycles: 4 },
  252: { ins: INS_IGN, mode: ADDR_ABSX, size: 3, cycles: 4 },
  4: { ins: INS_IGN, mode: ADDR_ZP, size: 2, cycles: 3 },
  68: { ins: INS_IGN, mode: ADDR_ZP, size: 2, cycles: 3 },
  100: { ins: INS_IGN, mode: ADDR_ZP, size: 2, cycles: 3 },
  20: { ins: INS_IGN, mode: ADDR_ZPX, size: 2, cycles: 4 },
  52: { ins: INS_IGN, mode: ADDR_ZPX, size: 2, cycles: 4 },
  84: { ins: INS_IGN, mode: ADDR_ZPX, size: 2, cycles: 4 },
  116: { ins: INS_IGN, mode: ADDR_ZPX, size: 2, cycles: 4 },
  212: { ins: INS_IGN, mode: ADDR_ZPX, size: 2, cycles: 4 },
  244: { ins: INS_IGN, mode: ADDR_ZPX, size: 2, cycles: 4 },
  // SHA (AHX) — Store A & X & (H+1)
  147: { ins: INS_SHA, mode: ADDR_POSTIDXIND, size: 2, cycles: 6 },
  159: { ins: INS_SHA, mode: ADDR_ABSY, size: 3, cycles: 5 },
  // SHS (TAS) — SP = A & X, then store SP & (H+1)
  155: { ins: INS_SHS, mode: ADDR_ABSY, size: 3, cycles: 5 },
  // SHY (SYA) — Store Y & (H+1)
  156: { ins: INS_SHY, mode: ADDR_ABSX, size: 3, cycles: 5 },
  // SHX (SXA) — Store X & (H+1)
  158: { ins: INS_SHX, mode: ADDR_ABSY, size: 3, cycles: 5 },
  // LAE (LAS) — A = X = SP = memory & SP
  187: { ins: INS_LAE, mode: ADDR_ABSY, size: 3, cycles: 4 },
  // ANE (XAA) — A = (A | magic) & X & immediate
  139: { ins: INS_ANE, mode: ADDR_IMM, size: 2, cycles: 2 },
  // LXA — A = X = (A | magic) & immediate
  171: { ins: INS_LXA, mode: ADDR_IMM, size: 2, cycles: 2 }
};
var KIND_READ = 0;
var KIND_WRITE = 1;
var KIND_SPECIAL = 2;
var OP_INS = new Uint8Array(256).fill(255);
var OP_MODE = new Uint8Array(256);
var OP_KIND = new Uint8Array(256);
var OP_STEP = new Uint8Array(256);
var STEP_NONE = 13;
var STEP_WRITE = 6;
for (const key of Object.keys(OPCODE_TABLE)) {
  const op = Number(key);
  const info = OPCODE_TABLE[op];
  OP_INS[op] = info.ins;
  OP_MODE[op] = info.mode;
  let kind = KIND_READ;
  switch (info.ins) {
    case INS_STA:
    case INS_STX:
    case INS_STY:
    case INS_SAX:
    case INS_SHA:
    case INS_SHS:
    case INS_SHX:
    case INS_SHY:
    case INS_ASL:
    case INS_LSR:
    case INS_ROL:
    case INS_ROR:
    case INS_INC:
    case INS_DEC:
    case INS_SLO:
    case INS_SRE:
    case INS_RLA:
    case INS_RRA:
    case INS_DCP:
    case INS_ISC:
      kind = KIND_WRITE;
      break;
    case INS_JSR:
    case INS_BRK:
    case INS_RTI:
    case INS_RTS:
    case INS_PHA:
    case INS_PHP:
    case INS_PLA:
    case INS_PLP:
      kind = KIND_SPECIAL;
      break;
  }
  if (info.mode === ADDR_REL || info.mode === ADDR_IMP || info.mode === ADDR_ACC || info.mode === ADDR_INDABS) {
    kind = KIND_SPECIAL;
  }
  OP_KIND[op] = kind;
  if (kind === KIND_SPECIAL) {
    OP_STEP[op] = STEP_NONE;
  } else if (kind === KIND_WRITE && (info.mode === ADDR_ABSX || info.mode === ADDR_ABSY || info.mode === ADDR_POSTIDXIND)) {
    OP_STEP[op] = info.mode + STEP_WRITE;
  } else {
    OP_STEP[op] = info.mode;
  }
}
var IRQ_SOURCE_FRAME = 2;
var IRQ_SOURCE_DMC = 4;

// ../../../../private/tmp/mariolab-jsnes/package/src/papu/channel-dm.js
var ChannelDM = class {
  static JSON_PROPERTIES = [
    "isEnabled",
    "irqEnabled",
    "loop",
    "irqFlag",
    "period",
    "timer",
    "outputLevel",
    "sample",
    "sampleAddress",
    "sampleLength",
    "currentAddress",
    "bytesRemaining",
    "buffer",
    "bufferEmpty",
    "shiftRegister",
    "bitsRemaining",
    "silence",
    "startDelay",
    "disableDelay",
    "lastFetchCycle"
  ];
  constructor(papu) {
    this.papu = papu;
    this.isEnabled = false;
    this.irqEnabled = false;
    this.loop = false;
    this.period = 428;
    this.irqFlag = false;
    this.timer = 428;
    this.outputLevel = 0;
    this.sample = 0;
    this.shiftRegister = 0;
    this.bitsRemaining = 8;
    this.silence = true;
    this.sampleAddress = 49152;
    this.sampleLength = 1;
    this.currentAddress = 49152;
    this.bytesRemaining = 0;
    this.buffer = 0;
    this.bufferEmpty = true;
    this.startDelay = 0;
    this.disableDelay = 0;
    this.lastFetchCycle = -100;
  }
  // Count down the delayed effects of $4015 writes. Called by the APU
  // once per CPU cycle while either is active. (The DMC timer itself is
  // clocked in PAPU.clockCycle().)
  clockDelays() {
    if (this.disableDelay !== 0 && --this.disableDelay === 0) {
      this.bytesRemaining = 0;
      this.papu.nes.cpu.stopDmcDma();
    }
    if (this.startDelay !== 0 && --this.startDelay === 0) {
      this._requestDma();
    }
  }
  // One output unit step (each time the timer expires).
  _clockOutput() {
    if (!this.silence) {
      if ((this.shiftRegister & 1) !== 0) {
        if (this.outputLevel <= 125) this.outputLevel += 2;
      } else {
        if (this.outputLevel >= 2) this.outputLevel -= 2;
      }
      this._updateSample();
    }
    this.shiftRegister >>= 1;
    if (--this.bitsRemaining === 0) {
      this.bitsRemaining = 8;
      if (this.bufferEmpty) {
        this.silence = true;
      } else {
        this.silence = false;
        this.shiftRegister = this.buffer;
        this.bufferEmpty = true;
        this._requestDma();
      }
    }
  }
  // Run the timer for `even` APU (even CPU) cycles while the DMC is idle:
  // silent, with an empty sample buffer. Then each output unit step just
  // shifts the (unused) shift register, and each new output cycle stays
  // silent and requests nothing. (The timer and periods are always even.)
  idleTimer(even) {
    const first = this.timer >> 1;
    if (even < first) {
      this.timer -= 2 * even;
      return;
    }
    const half = this.period >> 1;
    const after = even - first;
    const steps = 1 + Math.floor(after / half);
    this.timer = this.period - 2 * (after % half);
    this.shiftRegister = steps >= 8 ? 0 : this.shiftRegister >> steps;
    this.bitsRemaining = ((this.bitsRemaining - 1 - steps) % 8 + 8) % 8 + 1;
  }
  _updateSample() {
    this.papu._flushAudio();
    this.sample = this.outputLevel;
  }
  _requestDma() {
    if (!this.bufferEmpty || this.startDelay !== 0) return;
    const cpu = this.papu.nes.cpu;
    if (this.bytesRemaining > 0) {
      cpu.startDmcDma();
    } else if (cpu.cycles - this.lastFetchCycle <= 2) {
      cpu.startAbortedDmcDma();
    }
  }
  // Called by the CPU's DMA unit with the byte it read from currentAddress.
  dmaComplete(value) {
    const papu = this.papu;
    const cpu = papu.nes.cpu;
    this.lastFetchCycle = cpu.cycles;
    if (this.bytesRemaining === 0) return;
    papu.catchUp(cpu.cycles);
    this._fillBuffer(value);
    papu._scheduleNextEvent();
    cpu.nextEvent = 0;
  }
  _fillBuffer(value) {
    this.buffer = value;
    this.bufferEmpty = false;
    this.currentAddress = this.currentAddress === 65535 ? 32768 : this.currentAddress + 1;
    this.bytesRemaining--;
    if (this.bytesRemaining === 0) {
      if (this.loop) {
        this._restart();
      } else if (this.irqEnabled) {
        this._setIrq(true);
      }
    }
  }
  _restart() {
    this.currentAddress = this.sampleAddress;
    this.bytesRemaining = this.sampleLength;
  }
  _setIrq(active) {
    this.irqFlag = active;
    this.papu.nes.cpu.setIrqSource(IRQ_SOURCE_DMC, active);
  }
  writeReg(address, value) {
    if (address === 16400) {
      this.irqEnabled = (value & 128) !== 0;
      this.loop = (value & 64) !== 0;
      if (!this.irqEnabled) {
        this._setIrq(false);
      }
      this.period = this.papu.getDmcFrequency(value & 15) >> 3;
    } else if (address === 16401) {
      this.outputLevel = value & 127;
      this._updateSample();
    } else if (address === 16402) {
      this.sampleAddress = 49152 | value << 6;
    } else if (address === 16403) {
      this.sampleLength = value << 4 | 1;
    } else if (address === 16405) {
      this._setIrq(false);
      const put = this.papu._isPutCycle();
      if ((value & 16) === 0) {
        if (this.disableDelay === 0) {
          this.disableDelay = put ? 2 : 3;
        }
      } else {
        this.disableDelay = 0;
        if (this.bytesRemaining === 0) {
          this._restart();
          this.startDelay = put ? 2 : 3;
        }
      }
    }
  }
  setEnabled(value) {
    this.isEnabled = value;
  }
  getLengthStatus() {
    return this.bytesRemaining > 0 ? 1 : 0;
  }
  getIrqStatus() {
    return this.irqFlag ? 1 : 0;
  }
  toJSON() {
    return toJSON(this);
  }
  fromJSON(s) {
    fromJSON(this, s);
  }
};
var channel_dm_default = ChannelDM;

// ../../../../private/tmp/mariolab-jsnes/package/src/papu/channel-noise.js
var ChannelNoise = class {
  constructor(papu) {
    this.papu = papu;
    this.progTimerCount = 0;
    this.progTimerMax = 0;
    this.isEnabled = false;
    this.lengthCounter = 0;
    this.lengthCounterEnable = false;
    this.envDecayDisable = false;
    this.envDecayLoopEnable = false;
    this.envReset = false;
    this.shiftNow = false;
    this.envDecayRate = 0;
    this.envDecayCounter = 0;
    this.envVolume = 0;
    this.masterVolume = 0;
    this.shiftReg = 1;
    this.randomBit = 0;
    this.randomMode = 0;
    this.sampleValue = 0;
    this.tmp = 0;
    this.accValue = 0;
    this.accCount = 1;
    this.silentCycles = 0;
  }
  clockLengthCounter() {
    if (this.lengthCounterEnable && this.lengthCounter > 0) {
      this.lengthCounter--;
      if (this.lengthCounter === 0) {
        this.updateSampleValue();
      }
    }
  }
  clockEnvDecay() {
    if (this.envReset) {
      this.envReset = false;
      this.envDecayCounter = this.envDecayRate + 1;
      this.envVolume = 15;
    } else if (--this.envDecayCounter <= 0) {
      this.envDecayCounter = this.envDecayRate + 1;
      if (this.envVolume > 0) {
        this.envVolume--;
      } else {
        this.envVolume = this.envDecayLoopEnable ? 15 : 0;
      }
    }
    if (this.envDecayDisable) {
      this.masterVolume = this.envDecayRate;
    } else {
      this.masterVolume = this.envVolume;
    }
    this.updateSampleValue();
  }
  updateSampleValue() {
    if (this.isEnabled && this.lengthCounter > 0) {
      this.sampleValue = this.randomBit * this.masterVolume;
    }
  }
  writeReg(address, value) {
    if (address === 16396) {
      this.envDecayDisable = (value & 16) !== 0;
      this.envDecayRate = value & 15;
      this.envDecayLoopEnable = (value & 32) !== 0;
      this.lengthCounterEnable = (value & 32) === 0;
      if (this.envDecayDisable) {
        this.masterVolume = this.envDecayRate;
      } else {
        this.masterVolume = this.envVolume;
      }
    } else if (address === 16398) {
      this.progTimerMax = this.papu.getNoiseWaveLength(value & 15);
      this.randomMode = value >> 7;
    } else if (address === 16399) {
      if (this.isEnabled) {
        this.lengthCounter = this.papu.getLengthMax(value & 248);
      }
      this.envReset = true;
    }
  }
  setEnabled(value) {
    this.isEnabled = value;
    if (!value) {
      this.lengthCounter = 0;
    }
    this.updateSampleValue();
  }
  getLengthStatus() {
    return this.lengthCounter === 0 || !this.isEnabled ? 0 : 1;
  }
  toJSON() {
    return toJSON(this);
  }
  fromJSON(s) {
    fromJSON(this, s);
  }
  static JSON_PROPERTIES = [
    "isEnabled",
    "envDecayDisable",
    "envDecayLoopEnable",
    "lengthCounterEnable",
    "envReset",
    "shiftNow",
    "lengthCounter",
    "progTimerCount",
    "progTimerMax",
    "envDecayRate",
    "envDecayCounter",
    "envVolume",
    "masterVolume",
    "shiftReg",
    "randomBit",
    "randomMode",
    "sampleValue",
    "accValue",
    "accCount",
    "tmp"
  ];
};
var channel_noise_default = ChannelNoise;

// ../../../../private/tmp/mariolab-jsnes/package/src/papu/channel-square.js
var ChannelSquare = class {
  constructor(papu, square1) {
    this.papu = papu;
    this.dutyLookup = [
      0,
      1,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      1,
      1,
      0,
      0,
      0,
      0,
      0,
      0,
      1,
      1,
      1,
      1,
      0,
      0,
      0,
      1,
      0,
      0,
      1,
      1,
      1,
      1,
      1
    ];
    this.impLookup = [
      1,
      -1,
      0,
      0,
      0,
      0,
      0,
      0,
      1,
      0,
      -1,
      0,
      0,
      0,
      0,
      0,
      1,
      0,
      0,
      0,
      -1,
      0,
      0,
      0,
      -1,
      0,
      1,
      0,
      0,
      0,
      0,
      0
    ];
    this.sqr1 = square1;
    this.progTimerCount = 0;
    this.progTimerMax = 0;
    this.lengthCounter = 0;
    this.squareCounter = 0;
    this.sweepCounter = 0;
    this.sweepCounterMax = 0;
    this.sweepMode = 0;
    this.sweepShiftAmount = 0;
    this.envDecayRate = 0;
    this.envDecayCounter = 0;
    this.envVolume = 0;
    this.masterVolume = 0;
    this.dutyMode = 0;
    this.vol = 0;
    this.isEnabled = false;
    this.lengthCounterEnable = false;
    this.sweepActive = false;
    this.sweepCarry = false;
    this.envDecayDisable = false;
    this.envDecayLoopEnable = false;
    this.envReset = false;
    this.updateSweepPeriod = false;
    this.sweepResult = 0;
    this.sampleValue = 0;
    this.silentCycles = 0;
  }
  clockLengthCounter() {
    if (this.lengthCounterEnable && this.lengthCounter > 0) {
      this.lengthCounter--;
      if (this.lengthCounter === 0) {
        this.updateSampleValue();
      }
    }
  }
  clockEnvDecay() {
    if (this.envReset) {
      this.envReset = false;
      this.envDecayCounter = this.envDecayRate + 1;
      this.envVolume = 15;
    } else if (--this.envDecayCounter <= 0) {
      this.envDecayCounter = this.envDecayRate + 1;
      if (this.envVolume > 0) {
        this.envVolume--;
      } else {
        this.envVolume = this.envDecayLoopEnable ? 15 : 0;
      }
    }
    if (this.envDecayDisable) {
      this.masterVolume = this.envDecayRate;
    } else {
      this.masterVolume = this.envVolume;
    }
    this.updateSampleValue();
  }
  clockSweep() {
    if (--this.sweepCounter <= 0) {
      this.sweepCounter = this.sweepCounterMax + 1;
      if (this.sweepActive && this.sweepShiftAmount > 0 && this.progTimerMax > 7) {
        this.sweepCarry = false;
        if (this.sweepMode === 0) {
          this.progTimerMax += this.progTimerMax >> this.sweepShiftAmount;
          if (this.progTimerMax > 2047) {
            this.progTimerMax = 4095;
            this.sweepCarry = true;
          }
        } else {
          this.progTimerMax = this.progTimerMax - ((this.progTimerMax >> this.sweepShiftAmount) + (this.sqr1 ? 1 : 0));
        }
      }
    }
    if (this.updateSweepPeriod) {
      this.updateSweepPeriod = false;
      this.sweepCounter = this.sweepCounterMax + 1;
    }
  }
  updateSampleValue() {
    if (this.isEnabled && this.lengthCounter > 0 && this.progTimerMax > 7) {
      if (this.sweepMode === 0 && this.progTimerMax + (this.progTimerMax >> this.sweepShiftAmount) > 2047) {
        this.sampleValue = 0;
      } else {
        this.sampleValue = this.masterVolume * this.dutyLookup[(this.dutyMode << 3) + this.squareCounter];
      }
    } else {
      this.sampleValue = 0;
    }
  }
  writeReg(address, value) {
    let addrAdd = this.sqr1 ? 0 : 4;
    if (address === 16384 + addrAdd) {
      this.envDecayDisable = (value & 16) !== 0;
      this.envDecayRate = value & 15;
      this.envDecayLoopEnable = (value & 32) !== 0;
      this.dutyMode = value >> 6 & 3;
      this.lengthCounterEnable = (value & 32) === 0;
      if (this.envDecayDisable) {
        this.masterVolume = this.envDecayRate;
      } else {
        this.masterVolume = this.envVolume;
      }
      this.updateSampleValue();
    } else if (address === 16385 + addrAdd) {
      this.sweepActive = (value & 128) !== 0;
      this.sweepCounterMax = value >> 4 & 7;
      this.sweepMode = value >> 3 & 1;
      this.sweepShiftAmount = value & 7;
      this.updateSweepPeriod = true;
    } else if (address === 16386 + addrAdd) {
      this.progTimerMax &= 1792;
      this.progTimerMax |= value;
    } else if (address === 16387 + addrAdd) {
      this.progTimerMax &= 255;
      this.progTimerMax |= (value & 7) << 8;
      if (this.isEnabled) {
        this.lengthCounter = this.papu.getLengthMax(value & 248);
      }
      this.envReset = true;
    }
  }
  setEnabled(value) {
    this.isEnabled = value;
    if (!value) {
      this.lengthCounter = 0;
    }
    this.updateSampleValue();
  }
  getLengthStatus() {
    return this.lengthCounter === 0 || !this.isEnabled ? 0 : 1;
  }
  toJSON() {
    return toJSON(this);
  }
  fromJSON(s) {
    fromJSON(this, s);
  }
  static JSON_PROPERTIES = [
    "isEnabled",
    "lengthCounterEnable",
    "sweepActive",
    "envDecayDisable",
    "envDecayLoopEnable",
    "envReset",
    "sweepCarry",
    "updateSweepPeriod",
    "progTimerCount",
    "progTimerMax",
    "lengthCounter",
    "squareCounter",
    "sweepCounter",
    "sweepCounterMax",
    "sweepMode",
    "sweepShiftAmount",
    "envDecayRate",
    "envDecayCounter",
    "envVolume",
    "masterVolume",
    "dutyMode",
    "sweepResult",
    "sampleValue",
    "vol"
  ];
};
var channel_square_default = ChannelSquare;

// ../../../../private/tmp/mariolab-jsnes/package/src/papu/channel-triangle.js
var ChannelTriangle = class {
  constructor(papu) {
    this.papu = papu;
    this.progTimerCount = 0;
    this.progTimerMax = 0;
    this.triangleCounter = 0;
    this.isEnabled = false;
    this.sampleCondition = false;
    this.lengthCounter = 0;
    this.lengthCounterEnable = false;
    this.linearCounter = 0;
    this.lcLoadValue = 0;
    this.lcHalt = true;
    this.lcControl = false;
    this.tmp = 0;
    this.sampleValue = 15;
  }
  clockLengthCounter() {
    if (this.lengthCounterEnable && this.lengthCounter > 0) {
      this.lengthCounter--;
      if (this.lengthCounter === 0) {
        this.updateSampleCondition();
      }
    }
  }
  clockLinearCounter() {
    if (this.lcHalt) {
      this.linearCounter = this.lcLoadValue;
      this.updateSampleCondition();
    } else if (this.linearCounter > 0) {
      this.linearCounter--;
      this.updateSampleCondition();
    }
    if (!this.lcControl) {
      this.lcHalt = false;
    }
  }
  getLengthStatus() {
    return this.lengthCounter === 0 || !this.isEnabled ? 0 : 1;
  }
  // eslint-disable-next-line no-unused-vars
  readReg(address) {
    return 0;
  }
  writeReg(address, value) {
    if (address === 16392) {
      this.lcControl = (value & 128) !== 0;
      this.lcLoadValue = value & 127;
      this.lengthCounterEnable = !this.lcControl;
    } else if (address === 16394) {
      this.progTimerMax &= 1792;
      this.progTimerMax |= value;
    } else if (address === 16395) {
      this.progTimerMax &= 255;
      this.progTimerMax |= (value & 7) << 8;
      if (this.isEnabled) {
        this.lengthCounter = this.papu.getLengthMax(value & 248);
      }
      this.lcHalt = true;
    }
    this.updateSampleCondition();
  }
  clockProgrammableTimer(nCycles) {
    if (this.progTimerMax > 0) {
      this.progTimerCount += nCycles;
      while (this.progTimerMax > 0 && this.progTimerCount >= this.progTimerMax) {
        this.progTimerCount -= this.progTimerMax;
        if (this.isEnabled && this.lengthCounter > 0 && this.linearCounter > 0) {
          this.clockTriangleGenerator();
        }
      }
    }
  }
  clockTriangleGenerator() {
    this.triangleCounter++;
    this.triangleCounter &= 31;
  }
  setEnabled(value) {
    this.isEnabled = value;
    if (!value) {
      this.lengthCounter = 0;
    }
    this.updateSampleCondition();
  }
  updateSampleCondition() {
    this.sampleCondition = this.isEnabled && this.progTimerMax > 7 && this.linearCounter > 0 && this.lengthCounter > 0;
  }
  toJSON() {
    return toJSON(this);
  }
  fromJSON(s) {
    fromJSON(this, s);
  }
  static JSON_PROPERTIES = [
    "isEnabled",
    "sampleCondition",
    "lengthCounterEnable",
    "lcHalt",
    "lcControl",
    "progTimerCount",
    "progTimerMax",
    "triangleCounter",
    "lengthCounter",
    "linearCounter",
    "lcLoadValue",
    "sampleValue",
    "tmp"
  ];
};
var channel_triangle_default = ChannelTriangle;

// ../../../../private/tmp/mariolab-jsnes/package/src/papu/index.js
var CPU_FREQ_NTSC = 17897725e-1;
var FRAME_STEPS_4 = [7457, 14913, 22371, 29828, 29829];
var FRAME_STEPS_5 = [7457, 14913, 22371, 29829, 37281];
var FRAME_PERIOD_4 = 29830;
var FRAME_PERIOD_5 = 37282;
function noiseStep(state, mode) {
  const feedback = (state >> 14 ^ state >> (mode === 0 ? 13 : 8)) & 1;
  return state << 1 & 32767 | feedback;
}
var NOISE_TABLES = [null, null];
function noiseTables(mode) {
  let tables = NOISE_TABLES[mode];
  if (tables === null) {
    const next8 = new Uint16Array(32768);
    const ones8 = new Uint8Array(32768);
    for (let s = 0; s < 32768; s++) {
      let t = s;
      let ones = 0;
      for (let i = 0; i < 8; i++) {
        t = noiseStep(t, mode);
        ones += t & 1 ^ 1;
      }
      next8[s] = t;
      ones8[s] = ones;
    }
    tables = NOISE_TABLES[mode] = { next8, ones8 };
  }
  return tables;
}
var PAPU = class {
  constructor(nes) {
    this.nes = nes;
    this.lastCycle = 0;
    this.nextEventCycle = 0;
    this.square1 = new channel_square_default(this, true);
    this.square2 = new channel_square_default(this, false);
    this.triangle = new channel_triangle_default(this);
    this.noise = new channel_noise_default(this);
    this.dmc = new channel_dm_default(this);
    this.startedPlaying = false;
    this.recordOutput = false;
    this.triValue = 0;
    this.prevSampleL = 0;
    this.prevSampleR = 0;
    this.smpAccumL = 0;
    this.smpAccumR = 0;
    this.dacRange = 0;
    this.dcValue = 0;
    this.masterVolume = 256;
    this.panning = [80, 170, 100, 150, 128];
    this.setPanning(this.panning);
    this.initLengthLookup();
    this.initDmcFrequencyLookup();
    this.initNoiseWavelengthLookup();
    this.initDACtables();
    for (let i = 0; i < 20; i++) {
      if (i === 16) {
        this.writeReg(16400, 16);
      } else {
        this.writeReg(16384 + i, 0);
      }
    }
    this.sampleRate = this.nes.opts.sampleRate;
    this.emulateSound = this.nes.opts.emulateSound !== false;
    this.sampleTimerMax = Math.floor(
      1024 * CPU_FREQ_NTSC / this.sampleRate
    );
    this.sampleTimer = 0;
    this.updateChannelEnable(0);
    this.frameCycleCounter = 0;
    this.lastCycle = 0;
    this.frameStep = 0;
    this.countSequence = 0;
    this.sampleCount = 0;
    this.frameIrqEnabled = false;
    this.frameIrqActive = false;
    this.frameIrqClearPending = false;
    this.frameIrqClearDelay = 0;
    this.nextFrameEvent = FRAME_STEPS_4[0];
    this.pendingAudioCycles = 0;
    this.accCount = 0;
    this.smpSquare1 = 0;
    this.smpSquare2 = 0;
    this.smpTriangle = 0;
    this.smpDmc = 0;
    this.channelEnableValue = 255;
    this.maxSample = -5e5;
    this.minSample = 5e5;
    this._scheduleNextEvent();
  }
  // Read $4015 (APU status). Called by the CPU's bus.
  readReg(address) {
    this.catchUp(this.nes.cpu.cycles);
    const value = this._readStatus(address);
    this._scheduleNextEvent();
    return value;
  }
  // Write an APU register ($4000-$4017). Called by the CPU's bus.
  writeReg(address, value) {
    this.catchUp(this.nes.cpu.cycles);
    this._writeRegister(address, value);
    this._scheduleNextEvent();
  }
  // eslint-disable-next-line no-unused-vars
  _readStatus(address) {
    let tmp = 0;
    tmp |= this.square1.getLengthStatus();
    tmp |= this.square2.getLengthStatus() << 1;
    tmp |= this.triangle.getLengthStatus() << 2;
    tmp |= this.noise.getLengthStatus() << 3;
    tmp |= this.dmc.getLengthStatus() << 4;
    tmp |= this.nes.cpu.dataBus & 32;
    tmp |= (this.frameIrqActive ? 1 : 0) << 6;
    tmp |= this.dmc.getIrqStatus() << 7;
    if (this.frameIrqActive) {
      this.frameIrqClearPending = true;
      this.frameIrqClearDelay = this._isPutCycle() ? 1 : 2;
    }
    return tmp & 255;
  }
  _writeRegister(address, value) {
    this._flushAudio();
    if (address >= 16384 && address < 16388) {
      this.square1.writeReg(address, value);
    } else if (address >= 16388 && address < 16392) {
      this.square2.writeReg(address, value);
    } else if (address >= 16392 && address < 16396) {
      this.triangle.writeReg(address, value);
    } else if (address >= 16396 && address <= 16399) {
      this.noise.writeReg(address, value);
    } else if (address === 16400) {
      this.dmc.writeReg(address, value);
    } else if (address === 16401) {
      this.dmc.writeReg(address, value);
    } else if (address === 16402) {
      this.dmc.writeReg(address, value);
    } else if (address === 16403) {
      this.dmc.writeReg(address, value);
    } else if (address === 16405) {
      this.updateChannelEnable(value);
      this.dmc.writeReg(address, value);
    } else if (address === 16407) {
      this.countSequence = value >> 7 & 1;
      this.frameCycleCounter = this._isPutCycle() ? -3 : -4;
      this.frameStep = 0;
      this._updateNextFrameEvent();
      if (value & 64) {
        this.frameIrqEnabled = false;
        this.frameIrqClearPending = false;
        this._setFrameIrq(false);
      } else {
        this.frameIrqEnabled = true;
        this._setFrameIrq(this.frameIrqActive);
      }
      if (this.countSequence === 1) {
        this.clockQuarterFrame();
        this.clockHalfFrame();
      }
    }
  }
  // Updates channel enable status.
  // This is done on writes to the
  // channel enable register (0x4015),
  // and when the user enables/disables channels
  // in the GUI.
  updateChannelEnable(value) {
    this.channelEnableValue = value & 65535;
    this.square1.setEnabled((value & 1) !== 0);
    this.square2.setEnabled((value & 2) !== 0);
    this.triangle.setEnabled((value & 4) !== 0);
    this.noise.setEnabled((value & 8) !== 0);
    this.dmc.setEnabled((value & 16) !== 0);
  }
  // Clock the APU by one CPU cycle. Called by the CPU at the end of every
  // CPU cycle (after that cycle's bus access).
  //
  // Everything that the CPU can observe (the frame counter, length counter
  // status, IRQ flags and DMC DMA requests) is updated exactly, every cycle.
  // The parts that only affect the audio output (square/triangle/noise
  // timers and the output mixer) are batched up and run every few cycles
  // by _flushAudio() for speed.
  // --- Catch-up ---
  //
  // Like the PPU (see PPU.catchUp()), the APU isn't clocked every CPU cycle.
  // Between "events" (a frame counter step, the DMC timer expiring, an
  // audio sample being due, the short delays after a $4015/$4017 access),
  // all it does is count, so it can be advanced in bulk. The CPU calls
  // catchUp() on the cycle of the next event, and before any access to the
  // APU's registers.
  // Clock the APU up to and including CPU cycle `cycle`.
  catchUp(cycle) {
    while (this.lastCycle < cycle) {
      let next = this.nextEventCycle;
      if (next <= this.lastCycle) next = this.lastCycle + 1;
      if (next > cycle) {
        this._advance(cycle - this.lastCycle);
        this.lastCycle = cycle;
        return;
      }
      if (next - 1 > this.lastCycle) {
        this._advance(next - 1 - this.lastCycle);
        this.lastCycle = next - 1;
      }
      this.clockCycle(next);
      this.lastCycle = next;
      this._scheduleNextEvent();
    }
  }
  // Advance by n cycles, none of which is an event cycle, so only the
  // counters move.
  _advance(n) {
    if (this.emulateSound) this.pendingAudioCycles += n;
    this.frameCycleCounter += n;
    const a = this.lastCycle;
    const dmc = this.dmc;
    const even = (a + n >> 1) - (a >> 1);
    const timer = dmc.timer - 2 * even;
    if (timer > 0) {
      dmc.timer = timer;
    } else {
      dmc.idleTimer(even);
    }
  }
  // Work out the next cycle (after lastCycle) on which clockCycle() has
  // more to do than count.
  _scheduleNextEvent() {
    const last = this.lastCycle;
    const dmc = this.dmc;
    if ((this.frameIrqClearDelay | dmc.disableDelay | dmc.startDelay) !== 0) {
      this.nextEventCycle = last + 1;
      return;
    }
    let next = last + (this.nextFrameEvent - this.frameCycleCounter);
    if (!(dmc.silence && dmc.bufferEmpty)) {
      let even = last + 1;
      if (even & 1) even++;
      const steps = dmc.timer + 1 >> 1;
      const d = steps > 1 ? even + 2 * (steps - 1) : even;
      if (d < next) next = d;
    }
    this.nextEventCycle = next > last ? next : last + 1;
  }
  // Clock the APU by one CPU cycle (an event cycle; see catchUp()).
  clockCycle(cycle) {
    if (this.emulateSound) this.pendingAudioCycles++;
    const dmc = this.dmc;
    if ((this.frameIrqClearDelay | dmc.disableDelay | dmc.startDelay) !== 0) {
      this._clockDelays();
    }
    if (++this.frameCycleCounter >= this.nextFrameEvent) {
      this._advanceFrameSteps();
    }
    if ((cycle & 1) === 0) {
      dmc.timer -= 2;
      if (dmc.timer <= 0) {
        dmc.timer = dmc.period;
        dmc._clockOutput();
      }
    }
  }
  _clockDelays() {
    if (this.frameIrqClearDelay !== 0 && --this.frameIrqClearDelay === 0) {
      if (this.frameIrqClearPending) {
        this.frameIrqClearPending = false;
        this._setFrameIrq(false);
      }
    }
    this.dmc.clockDelays();
  }
  // Run the audio-only parts of the APU for the cycles accumulated since
  // the last flush. Called before anything that changes channel state
  // (register writes, frame counter clocks) so those take effect at
  // (nearly) the right time in the audio output.
  _flushAudio() {
    let nCycles = this.pendingAudioCycles;
    this.pendingAudioCycles = 0;
    while (nCycles > 0) {
      let n = this._cyclesToNextSample();
      if (nCycles < n) n = nCycles;
      this._clockChannels(n);
      nCycles -= n;
    }
    this._runSilentChannels();
  }
  // Catch up the channels that are being run lazily while silent.
  _runSilentChannels() {
    if (this.square1.silentCycles !== 0) this._runSilentSquare(this.square1);
    if (this.square2.silentCycles !== 0) this._runSilentSquare(this.square2);
    if (this.noise.silentCycles !== 0) this._runSilentNoise();
  }
  // Produce all the audio output samples due by the current CPU cycle.
  // Called at the end of each frame, so that a frame's samples are all
  // delivered by the time nes.frame() returns. Cycles after the last
  // sample stay pending: the triangle channel's output is interpolated at
  // the end of each batch of cycles (see accSample()), so splitting a
  // sample's cycles into two batches would change it slightly.
  flushAudioOutput() {
    if (!this.emulateSound) return;
    this.catchUp(this.nes.cpu.cycles);
    let n;
    while (this.pendingAudioCycles >= (n = this._cyclesToNextSample())) {
      this.pendingAudioCycles -= n;
      this._clockChannels(n);
    }
    this._scheduleNextEvent();
    this.nes.cpu.nextEvent = 0;
  }
  // CPU cycles until the next output sample is produced (at least 1).
  _cyclesToNextSample() {
    const n = (this.sampleTimerMax - this.sampleTimer >> 10) + 1;
    return n < 1 ? 1 : n;
  }
  // Clocks the square, triangle and noise channel timers and the audio
  // sample accumulator by nCycles CPU cycles.
  _clockChannels(nCycles) {
    let triangle = this.triangle;
    let square1 = this.square1;
    let square2 = this.square2;
    let noise = this.noise;
    if (triangle.progTimerMax > 0) {
      let count = triangle.progTimerCount - nCycles;
      if (count <= 0) {
        const period = triangle.progTimerMax + 1;
        const steps = Math.floor(-count / period) + 1;
        count += steps * period;
        if (triangle.linearCounter > 0 && triangle.lengthCounter > 0) {
          const counter = triangle.triangleCounter + steps & 31;
          triangle.triangleCounter = counter;
          if (triangle.isEnabled) {
            triangle.sampleValue = (counter >= 16 ? counter & 15 : 15 - (counter & 15)) << 4;
          }
        }
      }
      triangle.progTimerCount = count;
    }
    this.smpSquare1 += this._clockSquare(square1, nCycles);
    this.smpSquare2 += this._clockSquare(square2, nCycles);
    this._clockNoise(noise, nCycles);
    this.accSample(nCycles);
    this.sampleTimer += nCycles << 10;
    if (this.sampleTimer >= this.sampleTimerMax) {
      this.sample();
      this.sampleTimer -= this.sampleTimerMax;
    }
  }
  // Run a square channel's timer for nCycles CPU cycles. Returns the sum of
  // its output over those cycles.
  _clockSquare(square, nCycles) {
    if (!(square.isEnabled && square.lengthCounter > 0 && square.progTimerMax > 7)) {
      square.silentCycles += nCycles;
      return 0;
    }
    const period = square.progTimerMax + 1 << 1;
    let count = square.progTimerCount;
    if (count < 0) count = 0;
    let remaining = nCycles;
    let sum = 0;
    while (count <= remaining) {
      sum += square.sampleValue * count;
      remaining -= count;
      count = period;
      square.squareCounter = square.squareCounter + 1 & 7;
      square.updateSampleValue();
    }
    square.progTimerCount = count - remaining;
    return sum + square.sampleValue * remaining;
  }
  // Catch up a square channel's cycles postponed by _clockSquare().
  _runSilentSquare(square) {
    const remaining = square.silentCycles;
    square.silentCycles = 0;
    const period = square.progTimerMax + 1 << 1;
    let count = square.progTimerCount;
    if (count < 0) count = 0;
    if (count > remaining) {
      square.progTimerCount = count - remaining;
    } else {
      let rest = remaining - count;
      let steps = 1;
      if (rest < 4 * period) {
        while (rest >= period) {
          rest -= period;
          steps++;
        }
      } else {
        steps += Math.floor(rest / period);
        rest %= period;
      }
      square.squareCounter = square.squareCounter + steps & 7;
      square.progTimerCount = period - rest;
      square.sampleValue = 0;
    }
  }
  // Run the noise channel's timer for nCycles CPU cycles, accumulating its
  // output into noise.accValue/accCount. The output changes on the cycle
  // the timer reaches 0, and that cycle already counts with the new value.
  _clockNoise(noise, nCycles) {
    noise.accCount += nCycles;
    if (noise.sampleValue === 0 && !(noise.isEnabled && noise.lengthCounter > 0 && noise.masterVolume > 0)) {
      noise.silentCycles += nCycles;
      return;
    }
    if (noise.silentCycles !== 0) this._runSilentNoise();
    this._runNoise(noise, nCycles);
  }
  // Catch up the noise channel's cycles postponed by _clockNoise().
  _runSilentNoise() {
    const noise = this.noise;
    const n = noise.silentCycles;
    noise.silentCycles = 0;
    this._runNoise(noise, n);
  }
  _runNoise(noise, nCycles) {
    if (noise.progTimerMax <= 0) {
      noise.progTimerCount -= nCycles;
      noise.accValue += nCycles * noise.sampleValue;
      return;
    }
    let count = noise.progTimerCount;
    if (count < 1) count = 1;
    let remaining = nCycles;
    if (count > remaining) {
      noise.progTimerCount = count - remaining;
      noise.accValue += noise.sampleValue * remaining;
      return;
    }
    const period = noise.progTimerMax;
    const mode = noise.randomMode === 0 ? 0 : 1;
    const volume = noise.isEnabled && noise.lengthCounter > 0 ? noise.masterVolume : 0;
    let sum = noise.sampleValue * (count - 1);
    remaining -= count;
    let state = noiseStep(noise.shiftReg & 32767, mode);
    const firstBit = state & 1 ^ 1;
    const k = remaining / period | 0;
    remaining -= k * period;
    let ones = 0;
    let j = k;
    if (j >= 8) {
      const tables = noiseTables(mode);
      const next8 = tables.next8;
      const ones8 = tables.ones8;
      while (j >= 8) {
        ones += ones8[state];
        state = next8[state];
        j -= 8;
      }
    }
    for (; j > 0; j--) {
      state = noiseStep(state, mode);
      ones += state & 1 ^ 1;
    }
    const lastBit = state & 1 ^ 1;
    sum += volume * ((period - 1) * (firstBit + ones - lastBit) + (firstBit + ones) + lastBit * remaining);
    noise.shiftReg = state;
    noise.tmp = lastBit ? 0 : 32768;
    noise.randomBit = lastBit;
    noise.sampleValue = lastBit * volume;
    noise.progTimerCount = period - remaining;
    noise.accValue += sum;
  }
  // Set or clear the frame interrupt flag, updating the CPU's IRQ line.
  // The line is only asserted if IRQs are not inhibited by $4017 bit 6.
  _setFrameIrq(active) {
    this.frameIrqActive = active;
    this.nes.cpu.setIrqSource(IRQ_SOURCE_FRAME, active && this.frameIrqEnabled);
  }
  // The APU is clocked at half the CPU rate, so each CPU cycle is either the
  // first ("get") or second ("put") half of an APU cycle. The DMA unit
  // (which shares this clock) reads on get cycles and writes on put cycles,
  // so after an OAM DMA the CPU is always on a known phase; test ROMs rely
  // on this to time their $4015/$4017 accesses.
  // Returns true if the current CPU cycle is a "put" cycle.
  // See https://www.nesdev.org/wiki/APU#Glossary and https://www.nesdev.org/wiki/DMA
  _isPutCycle() {
    return (this.nes.cpu.cycles & 1) === 1;
  }
  // Fire any frame counter steps that are due. The step loop and period
  // wrap are separate: steps fire when the counter reaches each step's
  // cycle position, and the period wrap occurs when the counter reaches the
  // full period length (not immediately after the last step). This matters
  // because in 4-step mode, the last step fires at 29829 but the period wrap
  // (and 3rd IRQ assertion) occurs at 29830.
  // See https://www.nesdev.org/wiki/APU_Frame_Counter
  _advanceFrameSteps() {
    let steps = this.countSequence === 0 ? FRAME_STEPS_4 : FRAME_STEPS_5;
    let period = this.countSequence === 0 ? FRAME_PERIOD_4 : FRAME_PERIOD_5;
    for (; ; ) {
      if (this.frameStep < steps.length && this.frameCycleCounter >= steps[this.frameStep]) {
        this.fireFrameStep(this.frameStep);
        this.frameStep++;
      } else if (this.frameStep >= steps.length && this.frameCycleCounter >= period) {
        this.frameStep = 0;
        this.frameCycleCounter -= period;
        if (this.countSequence === 0) {
          this.frameIrqClearPending = false;
          this._setFrameIrq(this.frameIrqEnabled);
        }
      } else {
        break;
      }
    }
    this._updateNextFrameEvent();
  }
  // Cache the counter value at which _advanceFrameSteps next has work to
  // do, so clockCycle() only needs a single comparison.
  _updateNextFrameEvent() {
    let steps = this.countSequence === 0 ? FRAME_STEPS_4 : FRAME_STEPS_5;
    let period = this.countSequence === 0 ? FRAME_PERIOD_4 : FRAME_PERIOD_5;
    this.nextFrameEvent = this.frameStep < steps.length ? steps[this.frameStep] : period;
  }
  accSample(cycles) {
    if (this.triangle.sampleCondition) {
      this.triValue = Math.floor(
        (this.triangle.progTimerCount << 4) / (this.triangle.progTimerMax + 1)
      );
      if (this.triValue > 16) {
        this.triValue = 16;
      }
      if (this.triangle.triangleCounter >= 16) {
        this.triValue = 16 - this.triValue;
      }
      this.triValue += this.triangle.sampleValue;
    }
    this.smpTriangle += cycles * this.triValue;
    this.smpDmc += cycles * this.dmc.sample;
    this.accCount += cycles;
  }
  // Fire a frame counter step. Each step clocks different APU units depending
  // on the mode and step number.
  // See https://www.nesdev.org/wiki/APU_Frame_Counter
  fireFrameStep(step) {
    if (this.countSequence === 0) {
      switch (step) {
        case 0:
          this.clockQuarterFrame();
          break;
        case 1:
          this.clockQuarterFrame();
          this.clockHalfFrame();
          break;
        case 2:
          this.clockQuarterFrame();
          break;
        case 3:
          this.frameIrqClearPending = false;
          this._setFrameIrq(true);
          break;
        case 4:
          this.clockQuarterFrame();
          this.clockHalfFrame();
          this.frameIrqClearPending = false;
          this._setFrameIrq(true);
          break;
      }
    } else {
      switch (step) {
        case 0:
          this.clockQuarterFrame();
          break;
        case 1:
          this.clockQuarterFrame();
          this.clockHalfFrame();
          break;
        case 2:
          this.clockQuarterFrame();
          break;
        case 3:
          break;
        case 4:
          this.clockQuarterFrame();
          this.clockHalfFrame();
          break;
      }
    }
  }
  // Quarter frame: clock envelopes and triangle linear counter (~240Hz)
  clockQuarterFrame() {
    this._flushAudio();
    this.square1.clockEnvDecay();
    this.square2.clockEnvDecay();
    this.noise.clockEnvDecay();
    this.triangle.clockLinearCounter();
  }
  // Half frame: clock length counters and sweep units (~120Hz)
  clockHalfFrame() {
    this.triangle.clockLengthCounter();
    this.square1.clockLengthCounter();
    this.square2.clockLengthCounter();
    this.noise.clockLengthCounter();
    this.square1.clockSweep();
    this.square2.clockSweep();
  }
  // Samples the channels, mixes the output together, then writes to buffer.
  sample() {
    let square1, square2, triangle, dmc;
    const n = this.accCount;
    if (n > 0) {
      const s1 = this.smpSquare1;
      const s2 = this.smpSquare2;
      const t = this.smpTriangle;
      const d = this.smpDmc;
      square1 = s1 === 0 ? 0 : Math.floor((s1 << 4) / n);
      square2 = s2 === 0 ? 0 : Math.floor((s2 << 4) / n);
      triangle = t === 0 ? 0 : Math.floor(t / n);
      dmc = d === 0 ? 0 : Math.floor((d << 4) / n);
      this.accCount = 0;
    } else {
      square1 = this.square1.sampleValue << 4;
      square2 = this.square2.sampleValue << 4;
      triangle = this.triangle.sampleValue;
      dmc = this.dmc.sample << 4;
    }
    const noiseChannel = this.noise;
    const noiseAcc = noiseChannel.accValue;
    const noise = noiseAcc === 0 ? 0 : Math.floor((noiseAcc << 4) / noiseChannel.accCount);
    noiseChannel.accValue = noise >> 4;
    noiseChannel.accCount = 1;
    const squareTable = this.square_table;
    const tndTable = this.tnd_table;
    const squareMax = squareTable.length - 1;
    const tndMax = tndTable.length - 1;
    const triangle3 = 3 * triangle;
    const noise2 = noise << 1;
    let sq_index = square1 * this.stereoPosLSquare1 + square2 * this.stereoPosLSquare2 >> 8;
    let tnd_index = triangle3 * this.stereoPosLTriangle + noise2 * this.stereoPosLNoise + dmc * this.stereoPosLDMC >> 8;
    if (sq_index > squareMax) sq_index = squareMax;
    if (tnd_index > tndMax) tnd_index = tndMax;
    let sampleValueL = squareTable[sq_index] + tndTable[tnd_index] - this.dcValue;
    sq_index = square1 * this.stereoPosRSquare1 + square2 * this.stereoPosRSquare2 >> 8;
    tnd_index = triangle3 * this.stereoPosRTriangle + noise2 * this.stereoPosRNoise + dmc * this.stereoPosRDMC >> 8;
    if (sq_index > squareMax) sq_index = squareMax;
    if (tnd_index > tndMax) tnd_index = tndMax;
    let sampleValueR = squareTable[sq_index] + tndTable[tnd_index] - this.dcValue;
    let smpDiffL = sampleValueL - this.prevSampleL;
    this.prevSampleL += smpDiffL;
    this.smpAccumL += smpDiffL - (this.smpAccumL >> 10);
    sampleValueL = this.smpAccumL;
    let smpDiffR = sampleValueR - this.prevSampleR;
    this.prevSampleR += smpDiffR;
    this.smpAccumR += smpDiffR - (this.smpAccumR >> 10);
    sampleValueR = this.smpAccumR;
    if (sampleValueL > this.maxSample) {
      this.maxSample = sampleValueL;
    }
    if (sampleValueL < this.minSample) {
      this.minSample = sampleValueL;
    }
    if (this.nes.opts.onAudioSample) {
      this.nes.opts.onAudioSample(sampleValueL / 32768, sampleValueR / 32768);
    }
    this.smpSquare1 = 0;
    this.smpSquare2 = 0;
    this.smpTriangle = 0;
    this.smpDmc = 0;
  }
  getLengthMax(value) {
    return this.lengthLookup[value >> 3];
  }
  getDmcFrequency(value) {
    if (value >= 0 && value < 16) {
      return this.dmcFreqLookup[value];
    }
    return 0;
  }
  getNoiseWaveLength(value) {
    if (value >= 0 && value < 16) {
      return this.noiseWavelengthLookup[value];
    }
    return 0;
  }
  // Recalculate the sample timer for a non-standard host frame rate.
  // At 60fps the timer fires once per (CPU_FREQ / sampleRate) cycles. If the
  // host calls frame() at a different rate, scale proportionally so the total
  // audio output per second stays constant.
  setFrameRate(rate) {
    this.sampleTimerMax = Math.floor(
      1024 * CPU_FREQ_NTSC * rate / (this.sampleRate * 60)
    );
  }
  setPanning(pos) {
    for (let i = 0; i < 5; i++) {
      this.panning[i] = pos[i];
    }
    this.updateStereoPos();
  }
  setMasterVolume(value) {
    if (value < 0) {
      value = 0;
    }
    if (value > 256) {
      value = 256;
    }
    this.masterVolume = value;
    this.updateStereoPos();
  }
  updateStereoPos() {
    this.stereoPosLSquare1 = this.panning[0] * this.masterVolume >> 8;
    this.stereoPosLSquare2 = this.panning[1] * this.masterVolume >> 8;
    this.stereoPosLTriangle = this.panning[2] * this.masterVolume >> 8;
    this.stereoPosLNoise = this.panning[3] * this.masterVolume >> 8;
    this.stereoPosLDMC = this.panning[4] * this.masterVolume >> 8;
    this.stereoPosRSquare1 = this.masterVolume - this.stereoPosLSquare1;
    this.stereoPosRSquare2 = this.masterVolume - this.stereoPosLSquare2;
    this.stereoPosRTriangle = this.masterVolume - this.stereoPosLTriangle;
    this.stereoPosRNoise = this.masterVolume - this.stereoPosLNoise;
    this.stereoPosRDMC = this.masterVolume - this.stereoPosLDMC;
  }
  initLengthLookup() {
    this.lengthLookup = [
      10,
      254,
      20,
      2,
      40,
      4,
      80,
      6,
      160,
      8,
      60,
      10,
      14,
      12,
      26,
      14,
      12,
      16,
      24,
      18,
      48,
      20,
      96,
      22,
      192,
      24,
      72,
      26,
      16,
      28,
      32,
      30
    ];
  }
  initDmcFrequencyLookup() {
    this.dmcFreqLookup = new Array(16);
    this.dmcFreqLookup[0] = 3424;
    this.dmcFreqLookup[1] = 3040;
    this.dmcFreqLookup[2] = 2720;
    this.dmcFreqLookup[3] = 2560;
    this.dmcFreqLookup[4] = 2288;
    this.dmcFreqLookup[5] = 2032;
    this.dmcFreqLookup[6] = 1808;
    this.dmcFreqLookup[7] = 1712;
    this.dmcFreqLookup[8] = 1520;
    this.dmcFreqLookup[9] = 1280;
    this.dmcFreqLookup[10] = 1136;
    this.dmcFreqLookup[11] = 1024;
    this.dmcFreqLookup[12] = 848;
    this.dmcFreqLookup[13] = 672;
    this.dmcFreqLookup[14] = 576;
    this.dmcFreqLookup[15] = 432;
  }
  initNoiseWavelengthLookup() {
    this.noiseWavelengthLookup = new Array(16);
    this.noiseWavelengthLookup[0] = 4;
    this.noiseWavelengthLookup[1] = 8;
    this.noiseWavelengthLookup[2] = 16;
    this.noiseWavelengthLookup[3] = 32;
    this.noiseWavelengthLookup[4] = 64;
    this.noiseWavelengthLookup[5] = 96;
    this.noiseWavelengthLookup[6] = 128;
    this.noiseWavelengthLookup[7] = 160;
    this.noiseWavelengthLookup[8] = 202;
    this.noiseWavelengthLookup[9] = 254;
    this.noiseWavelengthLookup[10] = 380;
    this.noiseWavelengthLookup[11] = 508;
    this.noiseWavelengthLookup[12] = 762;
    this.noiseWavelengthLookup[13] = 1016;
    this.noiseWavelengthLookup[14] = 2034;
    this.noiseWavelengthLookup[15] = 4068;
  }
  initDACtables() {
    let value, ival, i;
    let max_sqr = 0;
    let max_tnd = 0;
    this.square_table = new Int32Array(32 * 16);
    this.tnd_table = new Int32Array(204 * 16);
    for (i = 0; i < 32 * 16; i++) {
      value = 95.52 / (8128 / (i / 16) + 100);
      value *= 0.98411;
      value *= 5e4;
      ival = Math.floor(value);
      this.square_table[i] = ival;
      if (ival > max_sqr) {
        max_sqr = ival;
      }
    }
    for (i = 0; i < 204 * 16; i++) {
      value = 163.67 / (24329 / (i / 16) + 100);
      value *= 0.98411;
      value *= 5e4;
      ival = Math.floor(value);
      this.tnd_table[i] = ival;
      if (ival > max_tnd) {
        max_tnd = ival;
      }
    }
    this.dacRange = max_sqr + max_tnd;
    this.dcValue = this.dacRange / 2;
  }
  toJSON() {
    this.catchUp(this.nes.cpu.cycles);
    this._runSilentChannels();
    let obj = toJSON(this);
    obj.dmc = this.dmc.toJSON();
    obj.noise = this.noise.toJSON();
    obj.square1 = this.square1.toJSON();
    obj.square2 = this.square2.toJSON();
    obj.triangle = this.triangle.toJSON();
    return obj;
  }
  fromJSON(s) {
    fromJSON(this, s);
    this.dmc.fromJSON(s.dmc);
    this.noise.fromJSON(s.noise);
    this.square1.fromJSON(s.square1);
    this.square2.fromJSON(s.square2);
    this.triangle.fromJSON(s.triangle);
    this._scheduleNextEvent();
  }
  static JSON_PROPERTIES = [
    "channelEnableValue",
    "sampleRate",
    "frameIrqEnabled",
    "frameIrqActive",
    "frameIrqClearPending",
    "frameIrqClearDelay",
    "nextFrameEvent",
    "pendingAudioCycles",
    "lastCycle",
    "startedPlaying",
    "recordOutput",
    "frameCycleCounter",
    "frameStep",
    "countSequence",
    "sampleTimer",
    "sampleTimerMax",
    "sampleCount",
    "triValue",
    "smpSquare1",
    "smpSquare2",
    "smpTriangle",
    "smpDmc",
    "accCount",
    "prevSampleL",
    "prevSampleR",
    "smpAccumL",
    "smpAccumR",
    "masterVolume",
    "stereoPosLSquare1",
    "stereoPosLSquare2",
    "stereoPosLTriangle",
    "stereoPosLNoise",
    "stereoPosLDMC",
    "stereoPosRSquare1",
    "stereoPosRSquare2",
    "stereoPosRTriangle",
    "stereoPosRNoise",
    "stereoPosRDMC",
    "maxSample",
    "minSample",
    "panning"
  ];
};
var papu_default = PAPU;
export {
  papu_default as default
};
