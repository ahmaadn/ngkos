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
NOTIFY_TX_DELETED: Final = "Transaksi dihapus."
NOTIFY_DETAIL_SAVED: Final = "Detail tersimpan: {label} {amount}"
NOTIFY_DETAIL_UPDATED: Final = "Detail transaksi diperbarui."
NOTIFY_DETAIL_DELETED: Final = "Detail transaksi dihapus."
NOTIFY_BUDGET_EXCEEDED: Final = "Anggaran {category} terlampaui ({percent:.1f}%)"
NOTIFY_BUDGET_WARNING: Final = "Anggaran {category} terpakai {percent:.1f}%"
NOTIFY_TRACK_CREATED: Final = "Track '{name}' ditambahkan."
NOTIFY_TRACK_UPDATED: Final = "Track '{name}' diperbarui."
NOTIFY_TRACK_DELETED: Final = "Track '{name}' dihapus. Semua transaksi tetap aman."

# Transaction detail (parent-child) UI copy
TX_DETAIL_TITLE: Final = "Detail Transaksi"
TX_DETAIL_EMPTY: Final = (
    "Belum ada rincian detail untuk transaksi ini.\n"
    "Tekan 'a' untuk menambah detail atau 's' untuk mengisi sisa."
)
TX_DETAIL_ADD_BUTTON: Final = "Tambah detail"
TX_DETAIL_FILL_BUTTON: Final = "Isi sisa"
TX_DETAIL_EDIT_BUTTON: Final = "Ubah detail"
TX_DETAIL_DELETE_BUTTON: Final = "Hapus detail"
TX_DETAIL_EDIT_PARENT_BUTTON: Final = "Ubah induk"
TX_DETAIL_DELETE_PARENT_BUTTON: Final = "Hapus induk"
TX_DETAIL_HINT: Final = (
    "a tambah · s isi sisa · enter/e ubah detail · d hapus detail · "
    "u ubah induk · x hapus induk · esc kembali"
)
TX_DETAIL_DELETE_CONFIRM: Final = "Hapus detail transaksi ini?\n\n{detail}"
TX_PARENT_DELETE_WARNING: Final = "Transaksi ini memiliki {count} detail yang akan ikut terhapus."
TX_RAISE_PARENT_CONFIRM: Final = (
    "{message}\n\nNaikkan nominal transaksi induk #{parent_id} ke {new_amount}?"
)
TX_RAISE_PARENT_LABEL: Final = "Naikkan (y)"
TX_PARENT_CONTEXT_BANNER: Final = "Induk: #{id} {note} · Total {total} · Sisa {remaining}"
TX_PARENT_LOCKED_HINT: Final = "Mengikuti transaksi induk"
TX_LIST_HINT: Final = (
    "enter detail · a/i/f catat · e/d ubah/hapus · / cari · b/n/t bulan · esc kembali · q keluar"
)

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

# Backup settings UI copy
BACKUP_SECTION_TITLE: Final = "Cadangan Otomatis"
BACKUP_STATUS_ENABLED: Final = "Aktif (setiap {hours} jam, simpan {keep})"
BACKUP_STATUS_DISABLED: Final = "Nonaktif (NGKOS_AUTO_BACKUP=0)"
BACKUP_LATEST_EMPTY: Final = "Belum ada"
BACKUP_COUNTS_TEXT: Final = "{auto_count} otomatis · {manual_count} manual"
BACKUP_NOW_BUTTON: Final = "Cadangkan sekarang"
BACKUP_HINT: Final = "b cadangkan sekarang · r reset semua data · esc kembali · q keluar"
NOTIFY_BACKUP_CREATED: Final = "Cadangan dibuat: {filename}"
