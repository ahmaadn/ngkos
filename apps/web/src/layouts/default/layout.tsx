import { useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router";
import {
  Button,
  ButtonGroup,
  Drawer,
  ScrollShadow,
  Tooltip,
} from "@heroui/react";
import {
  Calendar,
  ChevronLeft,
  ChevronRight,
  Menu,
  Moon,
  Plus,
  Sun,
} from "lucide-react";
import { BookSwitcher } from "../../components/BookSwitcher";
import { useApp } from "../../context/AppContext";
import { formatMonthLabel, getCurrentMonthKey } from "../../utils/date";
import {ALL_NAV_ITEMS, MOBILE_LEFT_PATHS, MOBILE_RIGHT_PATHS, NAV_GROUPS} from "./nav"

function SidebarNavList({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Navigasi utama" className="flex flex-col gap-5">
      {NAV_GROUPS.map((group) => (
        <div key={group.title} className="flex flex-col gap-1">
          <div className="px-2.5 pb-1 text-xs font-medium text-muted">
            {group.title}
          </div>
          {group.items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={onNavigate}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm transition-colors ${
                    isActive
                      ? "bg-default font-medium text-foreground"
                      : "text-muted hover:bg-default/50 hover:text-foreground"
                  }`
                }
              >
                <Icon className="size-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </div>
      ))}
    </nav>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  const {
    activeMonth,
    setActiveMonth,
    shiftActiveMonth,
    resetActiveMonth,
    theme,
    toggleTheme,
  } = useApp();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const monthInputRef = useRef<HTMLInputElement | null>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const currentMonth = getCurrentMonthKey();
  const isCurrentMonth = activeMonth === currentMonth;
  const isNewTxPage = location.pathname === "/transactions/new";

  const openNewTransaction = () => {
    if (isNewTxPage) return;
    navigate("/transactions/new", { state: { from: location.pathname } });
  };

  const activeNav =
    ALL_NAV_ITEMS.find((item) =>
      item.to === "/"
        ? location.pathname === "/"
        : location.pathname.startsWith(item.to)
    ) ?? ALL_NAV_ITEMS[0];

  const pageTitle = isNewTxPage ? "Catat Transaksi" : activeNav.label;

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar — HeroUI Docs style */}
      <aside className="hidden w-60 shrink-0 lg:block">
        <div className="sticky top-0 flex h-screen flex-col border-r border-separator/60 bg-background">
          <div className="flex h-16 items-center px-3">
            <BookSwitcher />
          </div>

          <ScrollShadow className="flex-1 px-3 py-2">
            <SidebarNavList />
          </ScrollShadow>

          <div className="p-4">
            <Button
              variant={isNewTxPage ? "secondary" : "primary"}
              fullWidth
              size="sm"
              isDisabled={isNewTxPage}
              onPress={openNewTransaction}
            >
              <Plus className="size-4" />
              <span>Catat Transaksi</span>
            </Button>
          </div>
        </div>
      </aside>

      {/* Mobile Navigation Drawer */}
      <Drawer.Backdrop
        isOpen={mobileMenuOpen}
        onOpenChange={setMobileMenuOpen}
        variant="blur"
      >
        <Drawer.Content placement="left">
          <Drawer.Dialog>
            <Drawer.CloseTrigger />
            <Drawer.Header className="pr-10">
              <BookSwitcher onBookSelected={() => setMobileMenuOpen(false)} />
            </Drawer.Header>
            <Drawer.Body className="py-2">
              <SidebarNavList onNavigate={() => setMobileMenuOpen(false)} />
            </Drawer.Body>
            <Drawer.Footer>
              <Button
                variant={isNewTxPage ? "secondary" : "primary"}
                fullWidth
                size="sm"
                isDisabled={isNewTxPage}
                onPress={() => {
                  setMobileMenuOpen(false);
                  openNewTransaction();
                }}
              >
                <Plus className="size-4" />
                <span>Catat Transaksi</span>
              </Button>
            </Drawer.Footer>
          </Drawer.Dialog>
        </Drawer.Content>
      </Drawer.Backdrop>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-separator/60 bg-background/85 backdrop-blur-md">
          <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
            <div className="flex min-w-0 items-center gap-2.5">
              <Button
                isIconOnly
                variant="ghost"
                size="sm"
                className="lg:hidden"
                aria-label="Buka menu navigasi"
                onPress={() => setMobileMenuOpen(true)}
              >
                <Menu className="size-4" />
              </Button>
              <h1 className="truncate text-base font-semibold tracking-tight text-foreground sm:text-lg">
                {pageTitle}
              </h1>
            </div>

            <div className="flex items-center gap-2">
              {/* Global Active Month Switcher */}
              <input
                ref={monthInputRef}
                type="month"
                aria-label="Pilih bulan aktif"
                value={activeMonth}
                onChange={(e) => setActiveMonth(e.target.value)}
                className="sr-only"
                tabIndex={-1}
              />
              <ButtonGroup size="sm" variant="secondary">
                <Button
                  isIconOnly
                  aria-label="Bulan sebelumnya"
                  onPress={() => shiftActiveMonth(-1)}
                >
                  <ChevronLeft className="size-4" />
                </Button>
                <Button
                  onPress={() => {
                    const el = monthInputRef.current;
                    if (!el) return;
                    if (typeof el.showPicker === "function") {
                      el.showPicker();
                    } else {
                      el.click();
                    }
                  }}
                >
                  <Calendar className="hidden size-3.5 text-muted sm:block" />
                  <span className="whitespace-nowrap">
                    {formatMonthLabel(activeMonth)}
                  </span>
                </Button>
                <Button
                  isIconOnly
                  aria-label="Bulan berikutnya"
                  onPress={() => shiftActiveMonth(1)}
                >
                  <ChevronRight className="size-4" />
                </Button>
              </ButtonGroup>

              {!isCurrentMonth && (
                <Button
                  variant="tertiary"
                  size="sm"
                  className="hidden sm:inline-flex"
                  onPress={resetActiveMonth}
                >
                  Bulan Ini
                </Button>
              )}

              {!isNewTxPage && (
                <Button
                  variant="primary"
                  size="sm"
                  className="hidden sm:inline-flex lg:hidden"
                  onPress={openNewTransaction}
                >
                  <Plus className="size-4" />
                  <span>Catat</span>
                </Button>
              )}

              <Tooltip delay={300}>
                <Tooltip.Trigger>
                  <Button
                    isIconOnly
                    variant="secondary"
                    size="sm"
                    aria-label={
                      theme === "dark"
                        ? "Ganti ke tema terang"
                        : "Ganti ke tema gelap"
                    }
                    onPress={toggleTheme}
                  >
                    {theme === "dark" ? (
                      <Sun className="size-4" />
                    ) : (
                      <Moon className="size-4" />
                    )}
                  </Button>
                </Tooltip.Trigger>
                <Tooltip.Content>
                  {theme === "dark" ? "Mode Terang" : "Mode Gelap"}
                </Tooltip.Content>
              </Tooltip>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 pt-6 pb-24 sm:px-6 lg:pb-10">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Navigasi cepat mobile"
        className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-around border-t border-separator bg-surface/95 px-2 py-1.5 backdrop-blur-md lg:hidden"
      >
        {ALL_NAV_ITEMS.filter((item) => MOBILE_LEFT_PATHS.has(item.to)).map(
          (item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex flex-col items-center gap-0.5 rounded-lg px-2.5 py-1 text-xs font-medium ${
                    isActive ? "text-accent" : "text-muted"
                  }`
                }
              >
                <Icon className="size-4" />
                <span>{item.shortLabel}</span>
              </NavLink>
            );
          }
        )}

        <Button
          variant={isNewTxPage ? "secondary" : "primary"}
          size="sm"
          className="h-9 rounded-full px-3.5 text-xs font-semibold shadow-sm"
          aria-label="Catat transaksi baru"
          isDisabled={isNewTxPage}
          onPress={openNewTransaction}
        >
          <Plus className="size-4" />
          <span>Catat</span>
        </Button>

        {ALL_NAV_ITEMS.filter((item) => MOBILE_RIGHT_PATHS.has(item.to)).map(
          (item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex flex-col items-center gap-0.5 rounded-lg px-2.5 py-1 text-xs font-medium ${
                    isActive ? "text-accent" : "text-muted"
                  }`
                }
              >
                <Icon className="size-4" />
                <span>{item.shortLabel}</span>
              </NavLink>
            );
          }
        )}

        <Button
          variant="ghost"
          size="sm"
          className="h-auto flex-col gap-0.5 px-2.5 py-1 text-xs font-medium text-muted"
          onPress={() => setMobileMenuOpen(true)}
        >
          <Menu className="size-4" />
          <span>Menu</span>
        </Button>
      </nav>
    </div>
  );
}
