import { useState } from "react";
import { useDebounce } from "@/hooks/use-debounce";

export function useTransactionFilters() {
  const [dateMode, setDateMode] = useState<"month" | "range">("month");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 200);

  return {
    dateMode,
    setDateMode,
    dateFrom,
    setDateFrom,
    dateTo,
    setDateTo,
    search,
    setSearch,
    debouncedSearch,
  };
}
