import { redirect } from "next/navigation";

// The analysis page is the home page; open the first recorded target (index order).
export default function Home() {
  redirect("/analysis/kepler-10");
}
