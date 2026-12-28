import { useLayoutEffect, useRef, useState } from "react";
import { Trash2 } from "lucide-react";
import type { Summary } from "@/lib/chat";
import { Button } from "../ui/button";

export function DeleteConversationDialog({
  item,
  remove,
  close,
}: {
  item: Summary;
  remove: (id: string) => Promise<void>;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.show();
    return () => dialog.close();
  }, []);

  async function erase() {
    setSaving(true);
    setError("");
    try {
      await remove(item.id);
      close();
    } catch (e) {
      setError((e as Error).message);
      setSaving(false);
    }
  }
  return (
    <dialog
      ref={ref}
      aria-labelledby="delete-title"
      aria-describedby="delete-description"
      className="absolute inset-0 z-10 m-auto w-[calc(100%-2rem)] max-w-md max-h-[calc(100%-2rem)] overscroll-contain rounded-2xl bg-white p-6 shadow-xl"
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          event.stopPropagation();
          if (!saving) close();
        }
      }}
      onCancel={(event) => {
        event.preventDefault();
        if (!saving) close();
      }}
    >
      <div className="flex gap-3 items-center">
        <span className="grid place-items-center size-10 shrink-0 rounded-full bg-red-50 text-red-700">
          <Trash2 size={19} />
        </span>
        <h2 id="delete-title" className="text-lg font-semibold tracking-tight">
          Delete conversation?
        </h2>
      </div>
      <p
        id="delete-description"
        className="mt-4 text-sm leading-6 text-slate-600 [overflow-wrap:anywhere]"
      >
        This will permanently delete{" "}
        <strong className="text-slate-900">“{item.title}”</strong> and all its
        messages. This cannot be undone.
      </p>
      {error && (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="mt-6 flex justify-end gap-3">
        <Button variant="outline" disabled={saving} onClick={close}>
          Cancel
        </Button>
        <Button variant="destructive" disabled={saving} onClick={erase}>
          {saving ? "Deleting…" : "Delete"}
        </Button>
      </div>
    </dialog>
  );
}
