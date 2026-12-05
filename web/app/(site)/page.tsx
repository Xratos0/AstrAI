import { redirect } from "next/navigation";

// Task 8 builds the analysis page; until then the root opens the first demo target.
export default function Home() {
  redirect("/analysis/kepler-10");
}
