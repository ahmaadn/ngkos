"""Full-screen form for creating or editing income, expense, and transfer entries."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Select, Static

from ngkos_cli.config import CategoryType, TransactionType
from ngkos_cli.domain.models import Transaction
from ngkos_cli.exceptions import NgkosError, ParentAmountExceededError
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui import messages
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.formatting import format_rupiah


class TransactionFormScreen(Screen[Transaction | None]):
    """Full-screen transaction form for creating or updating a transaction."""

    CSS = """
    TransactionFormScreen #parent-context {
        height: auto;
        padding: 0 1;
        margin-bottom: 1;
        color: $accent;
        background: $panel;
        border-left: thick $accent;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(
        self,
        service: ServiceNgkos,
        tx_type: TransactionType,
        initial: Transaction | None = None,
        *,
        parent: Transaction | None = None,
        prefill_amount: int | None = None,
    ) -> None:
        super().__init__()
        self._service = service
        self._tx_type = tx_type
        self._initial = initial
        self._parent_tx = parent
        if (
            self._parent_tx is None
            and initial is not None
            and initial.parent_transaction_id is not None
        ):
            self._parent_tx = self._service.get_transaction(initial.parent_transaction_id)
        self._prefill_amount = prefill_amount
        self._can_submit = True

    @property
    def _is_detail_mode(self) -> bool:
        return self._parent_tx is not None or (self._initial is not None and self._initial.is_child)

    def compose(self) -> ComposeResult:
        initial = self._initial
        parent = self._parent_tx
        is_detail = self._is_detail_mode
        type_labels = {
            "expense": "pengeluaran",
            "income": "pemasukan",
            "transfer": "transfer",
        }
        action_word = "Ubah" if initial else ("Tambah" if is_detail else "Catat")
        base_label = type_labels[self._tx_type]
        subject = f"detail {base_label}" if is_detail else base_label
        yield Static(f"{action_word} {subject}", id="title")

        accounts = self._service.list_accounts(include_inactive=False)
        account_options = [(acc.name, acc.id) for acc in accounts]
        if is_detail and parent is not None:
            active_account_ids = {acc_id for _, acc_id in account_options}
            if parent.account_id not in active_account_ids:
                account_options.append((f"{parent.account_name} (nonaktif)", parent.account_id))

        cat_type: CategoryType | None = (
            None
            if self._tx_type == "transfer"
            else ("income" if self._tx_type == "income" else "expense")
        )
        categories = (
            []
            if cat_type is None
            else self._service.list_categories(category_type=cat_type, include_inactive=False)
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

        if initial is not None:
            default_account_id = initial.account_id
            default_amount_text = str(initial.amount)
            default_date_text = initial.transaction_date.isoformat()
        elif parent is not None:
            default_account_id = parent.account_id
            default_amount_text = (
                str(self._prefill_amount) if self._prefill_amount is not None else ""
            )
            default_date_text = parent.transaction_date.isoformat()
        else:
            default_account_id = account_options[0][1] if account_options else Select.NULL
            default_amount_text = (
                str(self._prefill_amount) if self._prefill_amount is not None else ""
            )
            default_date_text = self._service.today().isoformat()

        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
            if parent is not None:
                banner = messages.TX_PARENT_CONTEXT_BANNER.format(
                    id=parent.id,
                    note=parent.note,
                    total=format_rupiah(parent.amount),
                    remaining=format_rupiah(parent.unallocated_amount),
                )
                yield Static(Text(banner), id="parent-context")

            yield Label("Nominal  (25000 · 25rb · 1,5jt)")
            yield Input(
                value=default_amount_text,
                id="amount",
            )

            account_label = (
                f"Akun  ({messages.TX_PARENT_LOCKED_HINT})"
                if is_detail
                else ("Akun asal" if self._tx_type == "transfer" else "Akun")
            )
            yield Label(account_label)
            if account_options:
                yield Select(
                    account_options,
                    value=default_account_id,
                    allow_blank=False,
                    id="account",
                    disabled=is_detail,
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
                    active_cat_ids = {cat_id for _, cat_id in category_options}
                    if initial is not None and initial.category_id in active_cat_ids:
                        default_cat_id = initial.category_id
                    elif parent is not None and parent.category_id in active_cat_ids:
                        default_cat_id = parent.category_id
                    else:
                        default_cat_id = category_options[0][1]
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
            date_label = (
                f"Tanggal  ({messages.TX_PARENT_LOCKED_HINT})"
                if is_detail
                else "Tanggal  (kemarin · 19/11 · 2026-11-19)"
            )
            yield Label(date_label)
            yield Input(
                value=default_date_text,
                id="tx-date",
                disabled=is_detail,
            )
            yield Label(missing_prereq, id="error", markup=False)
            with Horizontal(id="buttons"):
                yield LabelButton(
                    "Simpan", id="save", classes="primary", disabled=not self._can_submit
                )
                yield LabelButton("Batal", id="cancel")

        hint_text = (
            "tab isian · enter catatan: simpan · esc batal · q keluar"
            if is_detail
            else "tab isian · enter tanggal: simpan · esc batal · q keluar"
        )
        yield Static(hint_text, id="hint")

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
        submit_field = "note" if self._is_detail_mode else "tx-date"
        if event.input.id == submit_field and self._can_submit:
            self._save()
        else:
            self.focus_next()

    def _save(self, *, raise_parent: bool = False) -> None:
        if not self._can_submit:
            return

        amount_raw = self.query_one("#amount", Input).value
        note_raw = self.query_one("#note", Input).value
        date_raw = self.query_one("#tx-date", Input).value
        account_val = self.query_one("#account", Select).value

        if not self._is_detail_mode and account_val == Select.NULL:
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
                        "" if self._is_detail_mode else date_raw,
                        account=None if self._is_detail_mode else int(str(account_val)),
                        category=int(str(category_val)),
                        parent_transaction_id=(
                            self._parent_tx.id if self._parent_tx is not None else None
                        ),
                        raise_parent=raise_parent,
                    )
                else:
                    saved = self._service.update_transaction(
                        self._initial.id,
                        amount=amount_raw,
                        note=note_raw,
                        transaction_date=None if self._is_detail_mode else date_raw,
                        account=None if self._is_detail_mode else int(str(account_val)),
                        category=int(str(category_val)),
                        raise_parent=raise_parent,
                    )
        except ParentAmountExceededError as err:
            error_label = self.query_one("#error", Label)
            error_message = str(err)

            def on_confirmed(accepted: bool | None) -> None:
                if accepted:
                    self._save(raise_parent=True)
                else:
                    error_label.update(error_message)

            prompt = messages.TX_RAISE_PARENT_CONFIRM.format(
                message=error_message,
                parent_id=err.parent_id,
                new_amount=format_rupiah(err.new_allocated_amount),
            )
            self.app.push_screen(
                ConfirmModal(prompt, confirm_label=messages.TX_RAISE_PARENT_LABEL),
                on_confirmed,
            )
            return
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return

        self.dismiss(saved)
