import { NavLink } from "react-router";
import { NAV_GROUPS } from "@/components/layout/nav-items";

export interface SidebarNavListProps {
  onNavigate?: () => void;
}

export function SidebarNavList({ onNavigate }: SidebarNavListProps) {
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
