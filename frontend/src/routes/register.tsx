import { createFileRoute, Link, useNavigate, redirect } from "@tanstack/react-router";
import { useState } from "react";
import { AuthShell } from "@/components/auth-shell";
import { Backdrop } from "@/components/backdrop";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { register } from "@/services/auth";
import { toast } from "sonner";
import { getToken } from "@/lib/auth";

export const Route = createFileRoute("/register")({
  beforeLoad: () => {
    const token = getToken();
    if (token) {
      throw redirect({
        to: "/dashboard",
      });
    }
  },
  head: () => ({
    meta: [
      { title: "Create your account — CareerForge AI" },
      { name: "description", content: "Get your first resume analysis in under a minute." },
      { property: "og:title", content: "Create your account — CareerForge AI" },
      { property: "og:description", content: "Get your first resume analysis in under a minute." },
    ],
  }),
  component: RegisterPage,
});

function RegisterPage() {
  const nav = useNavigate();
  const [loading, setLoading] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  return (
    <div className="dark relative min-h-screen">
      <Backdrop />
      <AuthShell
        title="Create your account"
        subtitle="Get started with your account."
        footer={
          <>
            Already have an account?{" "}
            <Link to="/login" className="text-primary-glow hover:underline">
              Sign in
            </Link>
          </>
        }
      >
        <form
          className="space-y-4"
          onSubmit={async (e) => {
            console.log("DEBUG: onSubmit triggered");
            e.preventDefault();
            console.log("DEBUG: preventDefault called");
            console.log("DEBUG: Form data", { name, email, password });
            try {
              console.log("DEBUG: Setting loading to true");
              setLoading(true);
              console.log("DEBUG: About to call register()");
              const response = await register({
                name,
                email,
                password,
              });
              console.log("DEBUG: register() returned", response);
              toast.success(response.message || "Registration successful! Please sign in.");
              nav({ to: "/login" });
            } catch (error: any) {
              console.error("DEBUG: Error in onSubmit", error);
              toast.error(
                error.response?.data?.message ||
                "Registration failed"
              );
            } finally {
              console.log("DEBUG: Setting loading to false");
              setLoading(false);
            }
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="name">Full name</Label>
            <Input
              id="name"
              placeholder="Full name"
              required
              className="rounded-xl"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="email">Work email</Label>
            <Input
              id="email"
              type="email"
              placeholder="you@company.com"
              required
              className="rounded-xl"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              placeholder="8+ characters"
              required
              className="rounded-xl"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <div className="flex items-start gap-2 text-xs text-muted-foreground">
            <Checkbox id="terms" defaultChecked /> <span>I agree to the Terms and Privacy Policy.</span>
          </div>
          <Button type="submit" className="glow-primary w-full rounded-xl bg-primary hover:bg-primary/90" disabled={loading}>
            {loading ? "Creating account…" : "Create account"}
          </Button>
        </form>
      </AuthShell>
    </div>
  );
}
