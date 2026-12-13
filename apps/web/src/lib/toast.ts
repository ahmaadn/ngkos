import { toast } from "@heroui/react";

export type ToastTone = "success" | "warning" | "danger" | "info";

/**
 * Displays a HeroUI toast notification with the given message and semantic tone.
 */
export function showToast(message: string, tone: ToastTone = "success"): void {
  if (tone === "success") {
    toast.success(message);
  } else if (tone === "warning") {
    toast.warning(message);
  } else if (tone === "danger") {
    toast.danger(message);
  } else {
    toast.info(message);
  }
}
