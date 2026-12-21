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
NOTIFY_TRACK_CREATED: Final = "Track '{name}' ditambahkan."
NOTIFY_TRACK_UPDATED: Final = "Track '{name}' diperbarui."
NOTIFY_TRACK_DELETED: Final = "Track '{name}' dihapus. Semua transaksi tetap aman."

# Track transaksi UI copy
TRACK_TITLE: Final = "Track Transaksi"
TRACK_SUBTITLE: Final = "Kelompok kategori virtual untuk memantau ringkasan & tren transaksi."
TRACK_EMPTY: Final = (
    "Belum ada track transaksi. Buat track untuk mengelompokkan beberapa kategori "
    "dalam satu card analitik."
)
TRACK_ADD_BUTTON: Final = "+ Track baru"
TRACK_OPEN_BUTTON: Final = "Buka detail →"
TRACK_EDIT_BUTTON: Final = "Ubah"
TRACK_DELETE_BUTTON: Final = "Hapus"
TRACK_FORM_CREATE_TITLE: Final = "Tambah Track Transaksi"
TRACK_FORM_EDIT_TITLE: Final = "Ubah Track Transaksi"
TRACK_DELETE_CONFIRM: Final = (
    "Hapus track '{name}'?\n\n"
    "Track ini hanya pengelompokan virtual.\n"
    "Semua transaksi dan kategori asli tetap aman dan tidak berubah."
)
TRACK_LIST_HINT: Final = (
    "tab/panah pilih · enter buka · a tambah · e ubah · d hapus · "
    "1-8 periode · b/n bulan · esc kembali · q keluar"
)
TRACK_DETAIL_HINT: Final = (
    "enter/e ubah transaksi · c filter kategori · / cari · "
    "1-8 periode · b/n bulan · u ubah track · d hapus track · esc kembali"
)
TRACK_FORM_HINT: Final = "tab isian · spasi pilih kategori · ctrl+s simpan · esc batal · q keluar"
TRACK_NO_TX: Final = "Belum ada transaksi untuk track ini pada periode yang dipilih."
TRACK_NO_TX_FILTER: Final = "Tidak ada transaksi yang cocok dengan filter."
TRACK_NO_CATEGORIES: Final = "Belum ada kategori di dalam track ini."
TRACK_HOURLY_NOTE: Final = "berdasarkan waktu catat"
