import { matchPath, useLocation, useNavigate } from "react-router";
import { Button, Tooltip } from "@heroui/react";
import { NAV_GROUPS } from "@/components/layout/nav-items";

export interface SidebarNavListProps {
  collapsed?: boolean;
  onNavigate?: () => void;
}

export function SidebarNavList({
  collapsed = false,
  onNavigate,
}: SidebarNavListProps) {
  const location = useLocation();
  const navigate = useNavigate();

  return (
    <nav
      aria-label="Navigasi utama"
      className={`flex flex-col transition-[gap] duration-200 ${
        collapsed ? "gap-4" : "gap-5"
      }`}
    >
      {NAV_GROUPS.map((group) => (
        <div key={group.title} className="flex flex-col gap-1">
          <div
            aria-hidden={collapsed}
            className={`overflow-hidden whitespace-nowrap px-3 text-xs font-medium text-muted transition-[height,opacity,margin] duration-200 ${
              collapsed ? "mb-0 h-0 opacity-0" : "mb-1 h-4 opacity-100"
            }`}
          >
            {group.title}
          </div>
          {group.items.map((item) => {
            const Icon = item.icon;
            const isActive =
              matchPath(
                { path: item.to, end: item.to === "/" },
                location.pathname
              ) !== null;

            return (
              <Tooltip key={item.to} delay={200} isDisabled={!collapsed}>
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={collapsed ? item.label : undefined}
                  aria-current={isActive ? "page" : undefined}
                  onPress={() => {
                    navigate(item.to);
                    onNavigate?.();
                  }}
                  className={`h-9 w-full justify-start gap-2.5 overflow-hidden whitespace-nowrap rounded-xl px-3 text-sm font-normal ${
                    isActive
                      ? "bg-default font-medium text-foreground"
                      : "text-muted hover:bg-default/50 hover:text-foreground"
                  }`}
                >
                  <Icon className="size-4 shrink-0" />
                  <span
                    aria-hidden={collapsed}
                    className={`whitespace-nowrap transition-opacity duration-150 ${
                      collapsed ? "opacity-0" : "opacity-100"
                    }`}
                  >
                    {item.label}
                  </span>
                </Button>
                <Tooltip.Content placement="right">
                  {item.label}
                </Tooltip.Content>
              </Tooltip>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
