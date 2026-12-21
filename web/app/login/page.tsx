import { redirect } from "next/navigation";
import { Auth } from "@/components/Auth";
import { currentUser } from "@/lib/dal";
import { safePath } from "@/lib/courses";
import type { Params } from "@/lib/data";

export default async function Login({ searchParams }: { searchParams: Promise<Params> }) {
  if (await currentUser()) redirect("/my-courses");
  const params = await searchParams;
  return <Auth register={false} next={safePath(params.next)} expired={params.expired === "1"} />;
}
