# Third-Party Notices

This project is Copyright (c) 2026 Andrew Christison and Copyright (c)
2026 Dead Silicon, released under the MIT licence in `LICENSE`.

This project incorporates material from third-party sources. The
full notices required by their licences are reproduced here (see
docs/08-source-licensing.md for how each source is used).

## 1. MAME Z8000 core (BSD-3-Clause)

The Python port in `c900/cpu/z8001.py` + `c900/cpu/_ops.py` and the
instruction-encoding table `c900/cpu/opmap.json` derive from the MAME
Z8000 core. Copyright (c) The MAME Development Team, contributors
Juergen Buchmueller and Ernesto Corvi. Redistributed under the
BSD-3-Clause licence as follows:

    Copyright (c) The MAME Development Team

    Redistribution and use in source and binary forms, with or without
    modification, are permitted provided that the following conditions
    are met:

    1. Redistributions of source code must retain the above copyright
       notice, this list of conditions and the following disclaimer.
    2. Redistributions in binary form must reproduce the above copyright
       notice, this list of conditions and the following disclaimer in
       the documentation and/or other materials provided with the
       distribution.
    3. The name of the author may not be used to endorse or promote
       products derived from this software without specific prior
       written permission.

    THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
    IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
    WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
    ARE DISCLAIMED. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY
    DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
    DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE
    GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
    INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER
    IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR
    OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN
    IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

## 2. PyReveng3 (BSD-2-Clause)

Memory-map and EPROM-interleave facts are credited to Poul-Henning
Kamp's PyReveng3 (github.com/bsdphk/PyReveng3), BSD-2-Clause. Its
analysis output is expressed in this repo's own docs and code
comments; no PyReveng3 code is vendored. Should code derived from
PyReveng3 ever land in `tools/`, the BSD-2-Clause notice must
accompany it.

## 3. Michal Pleban — C900 emulators (Apache-2.0 / MIT, cited as reference)

Behaviour marked [S] in docs/07 cites Michal Pleban's Commodore 900
emulators as a reference: github.com/MichalPleban/cbm2-cbm900-emulator
(Apache-2.0) and github.com/MichalPleban/commodore-900-emulator (MIT).
All such behaviour is cross-checked against the real ROM dumps in this
repo's gates. Copyright (c) Michal Pleban; Apache License 2.0 / MIT as
applicable to his respective repositories.

## 4. ROM and disk images (not code)

The Coherent 0.7.3 disk images in `assets/` and the uncommitted C900
boot EPROM dumps are Commodore/MOS firmware or Mark Williams Coherent
binaries (Mark Williams Company released Coherent as open source under
the BSD-3-Clause licence in 2015; whether that release covers the
Commodore 900 port of 0.7.3 is not yet confirmed), used under the
README's development-only policy; they are not
covered by this project's MIT licence and remain the property of their
copyright holders.
