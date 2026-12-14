import { useNavigate, useSearchParams } from "react-router";
import { useSession } from "@/features/auth/api/use-session";
import { SelectBooksPanel } from "@/features/books/components/select-books-panel";

export function SelectBooks() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { data: session } = useSession();

  const view = searchParams.get("view") === "create" ? "create" : "select";

  const handleLogout = () => {
    navigate("/logout");
  };

  return (
    <SelectBooksPanel
      view={view}
      userEmail={session?.user.email}
      onBookSelected={() => navigate("/")}
      onOpenCreate={() => setSearchParams({ view: "create" })}
      onBackToSelect={() => setSearchParams({})}
      onLogout={handleLogout}
    />
  );
}
