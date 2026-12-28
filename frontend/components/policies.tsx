import { useEffect, useRef, useState } from "react";
import { BookOpen, Download, FileText, Trash2, Upload } from "lucide-react";
import { request } from "@/lib/api";
import { Button } from "./ui/button";

type Policy = {
  id: string;
  filename: string;
  chunks: number;
  created_at: string;
};
const root = "/api/policies";

export function Policies({ staff }: { staff: boolean }) {
  const [items, setItems] = useState<Policy[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("Loading policies…");
  const [removing, setRemoving] = useState<Policy>();
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    request(root)
      .then(setItems)
      .catch((e) => setError(e.message))
      .finally(() => setBusy(""));
  }, []);
  async function publish(file: File) {
    setError("");
    if (file.size > 5 * 1024 * 1024) {
      setError("Maximum file size is 5 MB.");
      return;
    }
    const form = new FormData();
    form.append("file", file);
    setBusy("Extracting text and indexing passages…");
    try {
      const item = await request(root, "POST", form);
      setItems((old) => [item, ...old]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  async function remove(item: Policy) {
    setBusy("Removing policy…");
    setError("");
    try {
      await request(root + "/" + item.id, "DELETE");
      setItems((old) => old.filter((p) => p.id !== item.id));
      setRemoving(undefined);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  return (
    <main className="max-w-7xl mx-auto p-5 sm:p-10">
      <header className="flex flex-wrap items-center justify-between gap-4 mb-7">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">HR policies</h1>
          <p className="mt-2 text-sm text-slate-500">
            Browse company documents or ask the AI Assistant about a policy.
          </p>
        </div>
        {staff && (
          <>
            <input
              hidden
              ref={input}
              type="file"
              accept=".pdf,.docx"
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (file) void publish(file);
              }}
            />
            <Button
              disabled={!!busy || !!removing}
              onClick={() => input.current?.click()}
            >
              <Upload size={17} />
              Upload policy
            </Button>
          </>
        )}
      </header>
      <section className="bg-white rounded-2xl border border-slate-200 shadow-xs">
        <div className="p-5 border-b border-slate-100">
          <h2 className="font-semibold">
            Published documents{" "}
            <span className="ml-2 rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600">
              {items.length}
            </span>
          </h2>
          {staff && (
            <p className="mt-2 text-sm text-slate-500">
              Text PDF or DOCX, up to 5 MB. Uploads are visible to all employees
              immediately. Use fictional data only.
            </p>
          )}
        </div>
        {busy && (
          <p role="status" className="p-5 text-sm text-teal-800">
            {busy}
          </p>
        )}
        {error && (
          <p role="alert" className="p-5 text-red-700 text-sm">
            {error}
          </p>
        )}
        {!items.length && !busy && !error && (
          <div className="text-center px-6 py-16">
            <BookOpen className="mx-auto text-teal-700 bg-teal-50 rounded-xl p-3 size-14" />
            <h3 className="mt-4 font-semibold">No published policies yet</h3>
            <p className="text-slate-500 text-sm mt-1">
              {staff
                ? "Upload a policy to make it searchable in chat."
                : "Policies will appear here once HR publishes them."}
            </p>
          </div>
        )}
        <ul className="divide-y divide-slate-100">
          {items.map((item) => (
            <li key={item.id} className="p-4 sm:p-5">
              <div className="flex gap-3 items-center">
                <FileText className="size-10 shrink-0 rounded-lg bg-teal-50 text-teal-800 p-2" />
                <div className="min-w-0 flex-1">
                  <h3 className="font-semibold text-sm [overflow-wrap:anywhere]">
                    {item.filename}
                  </h3>
                  <p className="text-slate-500 mt-1 text-xs">
                    {new Date(item.created_at).toLocaleDateString("en-GB", {
                      dateStyle: "medium",
                    })}{" "}
                    · {item.chunks} {item.chunks === 1 ? "passage" : "passages"}
                  </p>
                </div>
                <a
                  aria-label={"Download " + item.filename}
                  title="Download"
                  className="text-slate-500 hover:text-teal-800 p-2"
                  href={root + "/" + item.id}
                  download={item.filename}
                >
                  <Download size={18} />
                </a>
                {staff && (
                  <Button
                    variant="ghost"
                    disabled={!!busy}
                    title="Delete policy"
                    aria-label={"Delete " + item.filename}
                    className="hover:text-red-700"
                    onClick={() => setRemoving(item)}
                  >
                    <Trash2 size={17} />
                  </Button>
                )}
              </div>
              {removing?.id === item.id && (
                <div className="mt-4 bg-red-50 rounded-lg p-4 text-sm">
                  <p>
                    Delete this file and its search entries? Previous chats will
                    keep their quoted excerpts.
                  </p>
                  <div className="flex gap-2 justify-end mt-3">
                    <Button
                      disabled={!!busy}
                      variant="outline"
                      onClick={() => setRemoving(undefined)}
                    >
                      Cancel
                    </Button>
                    <Button
                      disabled={!!busy}
                      variant="destructive"
                      onClick={() => remove(item)}
                    >
                      Delete
                    </Button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
