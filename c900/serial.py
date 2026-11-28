"""RS-232 serial / terminal mux + keyboard (Tier 1)."""

class SerialMux:
    def __init__(self):
        self.key_state = 1  # start with '1' key available
        self.pending_key = None
        self.status_reads = 0

    def read(self, mode, addr):
        if addr == 0x0101:
            # keyboard status: bit 0 = key available
            if self.key_state in (1, 2):
                return 0x01
            return 0x00
        if addr == 0x0111:
            # keyboard data
            if self.key_state == 1:
                self.key_state = 2  # next will be '9'
                return 0x31  # '1'
            if self.key_state == 2:
                self.key_state = 0  # done
                return 0x39  # '9'
            return 0x00
        return 0

    def write(self, mode, addr, value):
        # trigger key sequence on first write to any port
        if self.key_state == 0 and self.pending_key is None:
            self.key_state = 1
