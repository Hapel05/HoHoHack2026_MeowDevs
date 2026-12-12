import { WorkspaceShell } from "@/components/workspace-shell";
import { MODEL } from "@/lib/assistant";

export default function HomePage() {
  return <WorkspaceShell model={MODEL} />;
}
