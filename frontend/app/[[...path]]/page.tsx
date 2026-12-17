import { notFound } from "next/navigation";
import Identity from "@/components/identity";
import Workspace from "@/components/workspace";

export default async function Page({
  params,
}: {
  params: Promise<{ path?: string[] }>;
}) {
  const { path } = await params;
  const screen = path?.join("/") ?? "login";
  if (["login", "register", "verify", "forgot", "reset"].includes(screen))
    return <Identity key={screen} screen={screen} />;
  if (
    [
      "dashboard",
      "profile",
      "notifications",
      "users",
      "audit",
      "manuscripts",
      "routing",
      "expertise",
      "invitations",
      "reviewers",
    ].includes(screen)
  )
    return <Workspace key={screen} screen={screen} />;
  if (
    path?.length === 2 &&
    path[0] === "manuscripts" &&
    /^[0-9a-f-]{36}$/i.test(path[1])
  )
    return <Workspace key={screen} screen="manuscripts" paperId={path[1]} />;
  notFound();
}
