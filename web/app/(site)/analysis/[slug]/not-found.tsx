import { getRequestDict } from "@/lib/i18n/server";

export default async function NotFound() {
  const dict = await getRequestDict();
  return <h1 className="text-lg font-medium">{dict.analysis.notFound}</h1>;
}
