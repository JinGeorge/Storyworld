import "./style.css";

export const metadata = { title: "Storyworld · Scenario setup" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
