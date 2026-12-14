import { useState } from "react";
import { Outlet, useLocation } from "react-router";
import { SplitPanelLayout } from "@/components/ui/split-panel-layout";

const SPLIT_ROUTE_ORDER: Record<string, number> = {
  "/register": 0,
  "/login": 1,
  "/forgot-password": 2,
  "/reset-password": 3,
  "/select-books": 4,
};

type SweepDirection = "none" | "forward" | "back";

export function SplitLayout() {
  const location = useLocation();
  const [navState, setNavState] = useState<{
    pathname: string;
    direction: SweepDirection;
  }>({
    pathname: location.pathname,
    direction: "none",
  });

  if (navState.pathname !== location.pathname) {
    const prevOrder = SPLIT_ROUTE_ORDER[navState.pathname];
    const nextOrder = SPLIT_ROUTE_ORDER[location.pathname];
    let nextDirection: SweepDirection = "none";
    if (
      prevOrder !== undefined &&
      nextOrder !== undefined &&
      prevOrder !== nextOrder
    ) {
      nextDirection = nextOrder > prevOrder ? "forward" : "back";
    }
    setNavState({
      pathname: location.pathname,
      direction: nextDirection,
    });
  }

  const animClass =
    navState.direction === "forward"
      ? "animate-auth-sweep-forward"
      : navState.direction === "back"
        ? "animate-auth-sweep-back"
        : "";

  return (
    <SplitPanelLayout>
      <div key={location.pathname} className={animClass}>
        <Outlet />
      </div>
    </SplitPanelLayout>
  );
}
