"""C900 keyboard: host characters -> scan-code key events.

The console keyboard sends scan codes, not ASCII; the Coherent
kernel's keyboard ISR translates them through its own key table
(ktab) and keeps the modifier state itself. Typing a character is
therefore a sequence of key events: a modifier press, the key's
make, and the modifier's break.

Evidence [C: docs/07 §15.7 "Keyboard break codes and the kernel
ktab"]: the Coherent 0.7.3 Hi.Res kernel's ktab (logical 3E:4E9C,
four bytes per scan code: flags, normal, shift, ctrl) gives every
mapping below; flags 0x40 mark the modifiers (0x1D Ctrl, 0x2A left
Shift, 0x36 right Shift, 0x38 Alt) and 0x08 the locks (0x3A Caps
Lock). The boot ROM's getchar tables (normal/shift, indexed by scan
code from ROM 0x76a7 and 0x770b) agree for every printable code. Codes are IBM PC/XT set-1
positions; the MCU sends 0x01-0x62 [S: PyReveng3 CBM900 keyboard
EPROM TABLE at 0xf8c].

Releases are signalled through the CIO (c900/cio.py release()):
PCDATA bit 2 set while PADATA holds the code [C: kernel ISR].

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

SC_ESC = 0x01
SC_BACKSPACE = 0x0E        # ktab normal 0x08, ctrl 0x7F [C]
SC_TAB = 0x0F
SC_ENTER = 0x1C
SC_CTRL = 0x1D             # ktab flags 0x40, modifier bit 0x10 [C]
SC_LSHIFT = 0x2A           # ktab flags 0x40, modifier bit 0x01 [C]
SC_RSHIFT = 0x36           # ktab flags 0x40, modifier bit 0x02 [C]
SC_ALT = 0x38              # ktab flags 0x40, modifier bit 0x20 [C]
SC_SPACE = 0x39
SC_CAPSLOCK = 0x3A         # ktab flags 0x08 (lock) [C]

# unshifted legends, from the kernel ktab "normal" column [C]
_ROWS_NORMAL = (
    (0x02, '1234567890-='),
    (0x10, 'qwertyuiop[]'),
    (0x1E, "asdfghjkl;'`"),
    (0x2B, '\\zxcvbnm,./'),
)
# shifted legends, from the kernel ktab "shift" column [C]
_ROWS_SHIFT = (
    (0x02, '!@#$%^&*()_+'),
    (0x10, 'QWERTYUIOP{}'),
    (0x1E, 'ASDFGHJKL:"~'),
    (0x2B, '|ZXCVBNM<>?'),
)

NORMAL = {}
SHIFTED = {}
for _base, _chars in _ROWS_NORMAL:
    for _i, _ch in enumerate(_chars):
        NORMAL[_ch] = _base + _i
for _base, _chars in _ROWS_SHIFT:
    for _i, _ch in enumerate(_chars):
        SHIFTED[_ch] = _base + _i
NORMAL[' '] = SC_SPACE
NORMAL['*'] = 0x37         # the '*' key (normal column) [C]; 0x36 is
                           # right Shift, not '*'
NORMAL['\r'] = SC_ENTER
NORMAL['\n'] = SC_ENTER
NORMAL['\t'] = SC_TAB
NORMAL['\b'] = SC_BACKSPACE
NORMAL['\x7f'] = SC_BACKSPACE   # host DEL key = the C900 Delete key
NORMAL['\x1b'] = SC_ESC
del SHIFTED['*']           # '*' is typed with its own key (0x37)


def key_events(ch):
    """One host character -> [(scan_code, is_break), ...].

    Unshifted keys are a make only (the MCU's break carries no
    character, so the kernel needs no release for them; release
    events are sent for modifiers so their state is restored).
    Shifted characters are wrapped in left-Shift make/break;
    control characters 0x01-0x1A (other than BS/TAB/LF/CR/ESC) are
    wrapped in Ctrl make/break around the letter key. Returns None
    for a character the C900 keyboard cannot type."""
    if ch in NORMAL:
        return [(NORMAL[ch], False)]
    if ch in SHIFTED:
        return [(SC_LSHIFT, False), (SHIFTED[ch], False),
                (SC_LSHIFT, True)]
    o = ord(ch)
    if 0x01 <= o <= 0x1A:
        letter = chr(o + 0x60)
        return [(SC_CTRL, False), (NORMAL[letter], False),
                (SC_CTRL, True)]
    return None


def text_events(text):
    """A string -> the flat list of key events; raises ValueError on
    a character the keyboard cannot type."""
    events = []
    for ch in text:
        ev = key_events(ch)
        if ev is None:
            raise ValueError('cannot type %r on the C900 keyboard' % ch)
        events.extend(ev)
    return events
