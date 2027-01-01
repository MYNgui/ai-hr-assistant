import { useState, type FormEvent } from "react";
import { Layers3, ArrowRight, Eye, EyeOff } from "lucide-react";
import { auth, type Identity } from "@/lib/auth";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

export function Login({ enter }: { enter: (identity: Identity) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const user = await auth("login", {
        email: String(form.get("email")).trim(),
        password: String(form.get("password")),
      });
      if (user) enter(user);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="min-h-dvh flex flex-col items-center justify-center p-5 bg-[radial-gradient(ellipse_at_top,#d6eee9,transparent_65%)]">
      <div className="flex gap-3 items-center text-xl font-bold tracking-tight mb-8">
        <span className="p-2 rounded-xl bg-teal-800 text-white">
          <Layers3 />
        </span>
        AI HR Assistant
      </div>
      <form
        onSubmit={submit}
        className="bg-white border border-slate-200 rounded-2xl shadow-sm w-full max-w-md p-7 sm:p-10 space-y-6"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Sign in</h1>
          <p className="text-slate-500 mt-2 text-sm">
            Use your work account to access your workspace.
          </p>
        </div>
        <label className="block text-sm font-semibold">
          Email address
          <Input
            name="email"
            type="email"
            autoComplete="username"
            placeholder="you@example.com"
            className="mt-2 h-11 font-normal"
            required
          />
        </label>
        <div>
          <label htmlFor="password" className="text-sm font-semibold">
            Password
          </label>
          <div className="relative mt-2">
            <Input
              id="password"
              name="password"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              className="pr-11 h-11"
              required
              maxLength={256}
            />
            <Button
              className="absolute top-1 right-1"
              type="button"
              variant="ghost"
              aria-label={visible ? "Hide password" : "Show password"}
              onClick={() => setVisible(!visible)}
            >
              {visible ? <EyeOff size={18} /> : <Eye size={18} />}
            </Button>
          </div>
        </div>
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        <Button className="w-full h-11" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
          <ArrowRight size={17} />
        </Button>
      </form>
      <p className="mt-5 text-xs text-slate-500">
        Build <code>{process.env.NEXT_PUBLIC_BUILD_SHA?.slice(0, 8) || "local"}</code>
      </p>
    </main>
  );
}
