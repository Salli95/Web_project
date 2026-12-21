import { redirect } from "next/navigation";
import { Auth } from "@/components/Auth";
import { currentUser } from "@/lib/dal";
import { safePath } from "@/lib/courses";
import type { Params } from "@/lib/data";

export default async function Register({ searchParams }: { searchParams: Promise<Params> }) {
  if (await currentUser()) redirect("/my-courses");
  return <Auth register next={safePath((await searchParams).next)} expired={false} />;
}
