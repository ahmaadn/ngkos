"""User-facing Indonesian UI strings for the ngkos TUI."""

from typing import Final

# Common actions
ACTION_CANCEL: Final = "Batal"
ACTION_DELETE_CONFIRM: Final = "Hapus (y)"
ACTION_SAVE: Final = "Simpan"
ACTION_BACK: Final = "Kembali"

# Confirm modal
CONFIRM_HINT: Final = "y setuju · esc batal"
CONFIRM_BINDING_CANCEL: Final = "Batal"
CONFIRM_BINDING_YES: Final = "Ya"
CONFIRM_BINDING_QUIT: Final = "Keluar"

# Notifications
NOTIFY_TX_SAVED: Final = "Tersimpan: {label} {amount}"
NOTIFY_TX_UPDATED: Final = "Transaksi diperbarui."
NOTIFY_BUDGET_EXCEEDED: Final = "Anggaran {category} terlampaui ({percent:.1f}%)"
NOTIFY_BUDGET_WARNING: Final = "Anggaran {category} terpakai {percent:.1f}%"
