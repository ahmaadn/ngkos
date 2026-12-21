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
  LogOut,
  Menu,
  Moon,
  PanelLeft,
  Plus,
  Sun,
} from "lucide-react";
import {
  ALL_NAV_ITEMS,
  MOBILE_LEFT_PATHS,
  MOBILE_RIGHT_PATHS,
} from "@/components/layout/nav-items";
import { SidebarNavList } from "@/components/layout/sidebar";
import { useAppStore } from "@/lib/app-store";
import { formatMonthLabel, getCurrentMonthKey } from "@/lib/format";

export interface AppShellProps {
  children: ReactNode;
  renderBookSwitcher?: (
    onBookSelected?: () => void,
    collapsed?: boolean
  ) => ReactNode;
}

export function AppShell({ children, renderBookSwitcher }: AppShellProps) {
  const activeMonth = useAppStore((s) => s.activeMonth);
  const setActiveMonth = useAppStore((s) => s.setActiveMonth);
  const shiftActiveMonth = useAppStore((s) => s.shiftActiveMonth);
  const resetActiveMonth = useAppStore((s) => s.resetActiveMonth);
  const theme = useAppStore((s) => s.theme);
  const toggleTheme = useAppStore((s) => s.toggleTheme);
  const sidebarCollapsed = useAppStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useAppStore((s) => s.toggleSidebar);
  const openNewTransactionDrawer = useAppStore(
    (s) => s.openNewTransactionDrawer
  );

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const monthInputRef = useRef<HTMLInputElement | null>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const currentMonth = getCurrentMonthKey();
  const isCurrentMonth = activeMonth === currentMonth;

  const activeNav =
    ALL_NAV_ITEMS.find((item) =>
      item.to === "/"
        ? location.pathname === "/"
        : location.pathname.startsWith(item.to)
    ) ?? ALL_NAV_ITEMS[0];

  const pageTitle = activeNav.label;

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground lg:h-dvh lg:flex-row lg:gap-2 lg:overflow-hidden lg:bg-surface-secondary/50 lg:pt-2 lg:pl-2">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden shrink-0 overflow-hidden transition-[width] duration-200 ease-out motion-reduce:transition-none lg:flex lg:flex-col lg:pb-2 ${
          sidebarCollapsed ? "w-14" : "w-60"
        }`}
      >
        <div className="flex h-full flex-col">
          <div className="flex h-14 items-center px-2">
            {renderBookSwitcher?.(undefined, sidebarCollapsed)}
          </div>

          <ScrollShadow className="flex-1 px-2 py-2">
            <SidebarNavList collapsed={sidebarCollapsed} />
          </ScrollShadow>

          <div className="flex flex-col gap-2 px-2 pt-3">
            <Tooltip delay={200} isDisabled={!sidebarCollapsed}>
              <Button
                variant="primary"
                fullWidth
                size="sm"
                aria-label={sidebarCollapsed ? "Catat Transaksi" : undefined}
                onPress={openNewTransactionDrawer}
                className="h-9 justify-start gap-2.5 overflow-hidden whitespace-nowrap rounded-xl px-3"
              >
                <Plus className="size-4 shrink-0" />
                <span
                  aria-hidden={sidebarCollapsed}
                  className={`whitespace-nowrap transition-opacity duration-150 ${
                    sidebarCollapsed ? "opacity-0" : "opacity-100"
                  }`}
                >
                  Catat Transaksi
                </span>
              </Button>
              <Tooltip.Content placement="right">
                Catat Transaksi
              </Tooltip.Content>
            </Tooltip>
            <Tooltip delay={200} isDisabled={!sidebarCollapsed}>
              <Button
                variant="ghost"
                fullWidth
                size="sm"
                aria-label={sidebarCollapsed ? "Keluar" : undefined}
                className="h-9 justify-start gap-2.5 overflow-hidden whitespace-nowrap rounded-xl px-3 text-muted hover:text-danger"
                onPress={() => navigate("/logout")}
              >
                <LogOut className="size-4 shrink-0" />
                <span
                  aria-hidden={sidebarCollapsed}
                  className={`whitespace-nowrap transition-opacity duration-150 ${
                    sidebarCollapsed ? "opacity-0" : "opacity-100"
                  }`}
                >
                  Keluar
                </span>
              </Button>
              <Tooltip.Content placement="right">Keluar</Tooltip.Content>
            </Tooltip>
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
              {renderBookSwitcher?.(() => setMobileMenuOpen(false))}
            </Drawer.Header>
            <Drawer.Body className="py-2">
              <SidebarNavList onNavigate={() => setMobileMenuOpen(false)} />
            </Drawer.Body>
            <Drawer.Footer className="flex flex-col gap-2">
              <Button
                variant="primary"
                fullWidth
                size="sm"
                onPress={() => {
                  setMobileMenuOpen(false);
                  openNewTransactionDrawer();
                }}
              >
                <Plus className="size-4" />
                <span>Catat Transaksi</span>
              </Button>
              <Button
                variant="ghost"
                fullWidth
                size="sm"
                className="text-muted hover:text-danger"
                onPress={() => {
                  setMobileMenuOpen(false);
                  navigate("/logout");
                }}
              >
                <LogOut className="size-4" />
                <span>Keluar</span>
              </Button>
            </Drawer.Footer>
          </Drawer.Dialog>
        </Drawer.Content>
      </Drawer.Backdrop>

      {/* Main Inset Panel */}
      <div className="flex min-w-0 flex-1 flex-col lg:overflow-y-auto lg:rounded-tl-4xl lg:border-t lg:border-l lg:border-border/80 lg:bg-background lg:shadow-surface">
        <header className="sticky top-0 z-30 border-b border-separator/60 bg-background/85 backdrop-blur-md">
          <div className="flex h-16 w-full items-center justify-between gap-3 px-4">
            <div className="flex min-w-0 items-center gap-2">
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
              <Tooltip delay={300}>
                <Button
                  isIconOnly
                  variant="ghost"
                  size="sm"
                  className="hidden lg:inline-flex"
                  aria-label={
                    sidebarCollapsed ? "Perluas sidebar" : "Ciutkan sidebar"
                  }
                  aria-expanded={!sidebarCollapsed}
                  onPress={toggleSidebar}
                >
                  <PanelLeft className="size-4" />
                </Button>
                <Tooltip.Content placement="bottom">
                  {sidebarCollapsed ? "Perluas sidebar" : "Ciutkan sidebar"}
                </Tooltip.Content>
              </Tooltip>
              <h1 className="truncate text-base font-semibold tracking-tight text-foreground sm:text-lg">
                {pageTitle}
              </h1>
            </div>

            <div className="flex items-center gap-2">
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

              <Button
                variant="primary"
                size="sm"
                className="hidden sm:inline-flex lg:hidden"
                onPress={openNewTransactionDrawer}
              >
                <Plus className="size-4" />
                <span>Catat</span>
              </Button>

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

        <main className="mx-auto w-full max-w-8xl flex-1 px-4 pt-6 pb-24 sm:px-6 lg:pb-10">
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
          variant="primary"
          size="sm"
          className="h-9 rounded-full px-3.5 text-xs font-semibold shadow-sm"
          aria-label="Catat transaksi baru"
          onPress={openNewTransactionDrawer}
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
