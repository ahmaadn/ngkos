"""Full-screen form for creating or editing income, expense, and transfer entries."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Select, Static

from ngkos_cli.config import CategoryType, TransactionType
from ngkos_cli.domain.models import Transaction
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui.widgets import LabelButton


class TransactionFormScreen(Screen[Transaction | None]):
    """Full-screen transaction form for creating or updating a transaction."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(
        self,
        service: ServiceNgkos,
        tx_type: TransactionType,
        initial: Transaction | None = None,
    ) -> None:
        super().__init__()
        self._service = service
        self._tx_type = tx_type
        self._initial = initial
        self._can_submit = True

    def compose(self) -> ComposeResult:
        initial = self._initial
        type_labels = {
            "expense": "pengeluaran",
            "income": "pemasukan",
            "transfer": "transfer",
        }
        action_word = "Ubah" if initial else "Catat"
        yield Static(f"{action_word} {type_labels[self._tx_type]}", id="title")

        accounts = self._service.list_accounts(include_inactive=False)
        account_options = [(acc.name, acc.id) for acc in accounts]

        cat_type: CategoryType | None = (
            None
            if self._tx_type == "transfer"
            else ("income" if self._tx_type == "income" else "expense")
        )
        categories = (
            []
            if cat_type is None
            else self._service.list_categories(
                category_type=cat_type, include_inactive=False
            )
        )
        category_options = [(cat.name, cat.id) for cat in categories]

        missing_prereq = ""
        if not account_options:
            missing_prereq = "Belum ada akun aktif."
        elif self._tx_type == "transfer" and len(account_options) < 2:
            missing_prereq = "Transfer membutuhkan minimal 2 akun aktif."
        elif self._tx_type != "transfer" and not category_options:
            missing_prereq = "Belum ada kategori aktif untuk tipe ini."

        if missing_prereq:
            self._can_submit = False

        default_account_id = (
            initial.account_id
            if initial
            else (account_options[0][1] if account_options else Select.NULL)
        )

        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Nominal  (25000 · 25rb · 1,5jt)")
                yield Input(
                    value=str(initial.amount) if initial else "",
                    id="amount",
                )

                yield Label("Akun asal" if self._tx_type == "transfer" else "Akun")
                if account_options:
                    yield Select(
                        account_options,
                        value=default_account_id,
                        allow_blank=False,
                        id="account",
                    )
                else:
                    yield Select([], allow_blank=True, id="account", disabled=True)

                if self._tx_type == "transfer":
                    yield Label("Akun tujuan")
                    if len(account_options) >= 2:
                        default_to_id = (
                            initial.to_account_id
                            if initial and initial.to_account_id is not None
                            else account_options[1][1]
                        )
                        yield Select(
                            account_options,
                            value=default_to_id,
                            allow_blank=False,
                            id="to-account",
                        )
                    else:
                        yield Select(
                            account_options,
                            allow_blank=True,
                            id="to-account",
                            disabled=True,
                        )
                else:
                    yield Label("Kategori")
                    if category_options:
                        default_cat_id = (
                            initial.category_id
                            if initial and initial.category_id is not None
                            else category_options[0][1]
                        )
                        yield Select(
                            category_options,
                            value=default_cat_id,
                            allow_blank=False,
                            id="category",
                        )
                    else:
                        yield Select(
                            [],
                            allow_blank=True,
                            id="category",
                            disabled=True,
                        )

                yield Label("Catatan")
                yield Input(
                    value=initial.note if initial else "",
                    id="note",
                )
                yield Label("Tanggal  (kemarin · 19/11 · 2026-11-19)")
                yield Input(
                    value=(
                        initial.transaction_date if initial else self._service.today()
                    ).isoformat(),
                    id="tx-date",
                )
                yield Label(missing_prereq, id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton(
                        "Simpan", id="save", disabled=not self._can_submit
                    )
                    yield LabelButton("Batal", id="cancel")

        yield Static(
            "tab isian · enter tanggal: simpan · esc batal · q keluar",
            id="hint",
        )

    def on_mount(self) -> None:
        self.query_one("#amount", Input).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "save":
            self._save()
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if event.input.id == "tx-date" and self._can_submit:
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        if not self._can_submit:
            return

        amount_raw = self.query_one("#amount", Input).value
        note_raw = self.query_one("#note", Input).value
        date_raw = self.query_one("#tx-date", Input).value
        account_val = self.query_one("#account", Select).value

        if account_val == Select.NULL:
            self.query_one("#error", Label).update("Pilih akun terlebih dahulu.")
            return

        try:
            if self._tx_type == "transfer":
                to_account_val = self.query_one("#to-account", Select).value
                if to_account_val == Select.NULL:
                    self.query_one("#error", Label).update("Pilih akun tujuan.")
                    return
                if self._initial is None:
                    saved = self._service.record_transaction(
                        "transfer",
                        amount_raw,
                        note_raw,
                        date_raw,
                        account=int(str(account_val)),
                        to_account=int(str(to_account_val)),
                    )
                else:
                    saved = self._service.update_transaction(
                        self._initial.id,
                        amount=amount_raw,
                        note=note_raw,
                        transaction_date=date_raw,
                        account=int(str(account_val)),
                        to_account=int(str(to_account_val)),
                    )
            else:
                category_val = self.query_one("#category", Select).value
                if category_val == Select.NULL:
                    self.query_one("#error", Label).update("Pilih kategori.")
                    return
                tx_type: CategoryType = "income" if self._tx_type == "income" else "expense"
                if self._initial is None:
                    saved = self._service.record_transaction(
                        tx_type,
                        amount_raw,
                        note_raw,
                        date_raw,
                        account=int(str(account_val)),
                        category=int(str(category_val)),
                    )
                else:
                    saved = self._service.update_transaction(
                        self._initial.id,
                        amount=amount_raw,
                        note=note_raw,
                        transaction_date=date_raw,
                        account=int(str(account_val)),
                        category=int(str(category_val)),
                    )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return

        self.dismiss(saved)
