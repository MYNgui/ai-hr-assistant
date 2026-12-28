"use client";
import { useState, useEffect } from "react";
import { Sidebar, type Section } from "@/components/sidebar";
import { auth, type Identity } from "@/lib/auth";
import { useChat } from "@/components/chat/use-chat";
import { QuickChat } from "@/components/chat/quick-chat";
import { Chat } from "@/components/chat/chat";
import { Policies } from "@/components/policies";
import { Leave } from "@/components/leave/leave";
import { Directory } from "@/components/directory";
import { Login } from "@/components/login";
import { Profile } from "@/components/profile";

export default function Workspace() {
  const [section, setSection] = useState<Section>("home");
  const [user, setUser] = useState<Identity | null>();
  const [failed, setFailed] = useState(false);
  const [logoutError, setLogoutError] = useState(false);
  useEffect(() => {
    let active = true;
    const channel = new BroadcastChannel("hr-auth");
    function refresh() {
      location.reload();
    }
    channel.onmessage = refresh;
    function expire() {
      if (active) setUser(null);
    }
    window.addEventListener("session-ended", expire);
    auth("me")
      .then((identity) => {
        if (active) setUser(identity);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
      channel.close();
      window.removeEventListener("session-ended", expire);
    };
  }, []);
  useEffect(() => {
    if (!user) return;
    let active = true;
    function recheck() {
      auth("me")
        .then((identity) => {
          if (
            active &&
            (identity?.role !== user?.role ||
              identity?.email !== user?.email ||
              identity?.employee_id !== user?.employee_id)
          )
            location.reload();
        })
        .catch(() => {
          if (active) setFailed(true);
        });
    }
    const timer = setInterval(recheck, 30000);
    window.addEventListener("focus", recheck);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("focus", recheck);
    };
  }, [user]);
  useEffect(() => {
    function readSection() {
      setSection(
        location.hash === "#policies"
          ? "policies"
          : location.hash === "#chat"
            ? "chat"
            : location.hash === "#leave"
              ? "leave"
              : "home",
      );
      window.scrollTo(0, 0);
    }
    readSection();
    window.addEventListener("hashchange", readSection);
    return () => window.removeEventListener("hashchange", readSection);
  }, []);
  useEffect(() => {
    const title = !user
      ? "Sign in"
      : section === "policies"
        ? "Policies"
        : section === "chat"
          ? "AI Assistant"
          : section === "leave"
            ? "Leave"
            : user.role === "employee"
              ? "My profile"
              : "Employees";
    document.title = title + " | AI HR Assistant";
  }, [section, user]);
  function update(identity: Identity | null) {
    if (!identity) {
      history.replaceState(null, "", location.pathname + location.search);
      setSection("home");
    }
    setLogoutError(false);
    setUser(identity);
    const channel = new BroadcastChannel("hr-auth");
    channel.postMessage("changed");
    channel.close();
  }
  async function logout() {
    try {
      await auth("logout");
      update(null);
    } catch {
      setLogoutError(true);
    }
  }
  if (failed)
    return (
      <main className="text-center p-12">
        Service unavailable.{" "}
        <button className="underline" onClick={() => location.reload()}>
          Retry
        </button>
      </main>
    );
  if (user === undefined)
    return <main className="p-12 text-center">Loading workspace…</main>;
  if (!user) return <Login enter={update} />;
  return (
    <SignedIn
      key={user.email}
      user={user}
      section={section}
      logout={logout}
      logoutError={logoutError}
    />
  );
}

function SignedIn({
  user,
  section,
  logout,
  logoutError,
}: {
  user: Identity;
  section: Section;
  logout: () => void;
  logoutError: boolean;
}) {
  const [quickOpen, setQuickOpen] = useState(false);
  const [previous, setPrevious] = useState<Section>(section);
  const full = section === "chat";
  const chat = useChat(full || quickOpen);
  useEffect(() => {
    if (section !== "chat") setPrevious(section);
  }, [section]);
  const page = full ? previous : section;
  const quickChat = !full && (
    <QuickChat state={chat} open={quickOpen} setOpen={setQuickOpen} />
  );
  function returnToQuickChat() {
    setQuickOpen(true);
    location.hash =
      previous === "policies"
        ? "policies"
        : previous === "leave"
          ? "leave"
          : user.role === "employee"
            ? "profile"
            : "employees";
  }
  return (
    <div className="min-h-dvh lg:flex">
      <Sidebar user={user} section={section} logout={logout} />
      <div className="min-w-0 flex-1">
        {logoutError && (
          <p role="alert" className="text-red-700 text-center p-3">
            Sign out failed. Please retry.
          </p>
        )}
        <div hidden={full} className="pb-16">
          {page === "policies" ? (
            <Policies staff={user.role !== "employee"} />
          ) : page === "leave" ? (
            <Leave staff={user.role !== "employee"} suspended={full}>
              {quickChat}
            </Leave>
          ) : page === "home" ? (
            user.role === "employee" ? (
              <Profile id={user.employee_id!} />
            ) : (
              <Directory admin={user.role === "admin"} />
            )
          ) : null}
        </div>
        {full ? (
          <Chat state={chat} returnTo={returnToQuickChat} />
        ) : (
          page !== "leave" && quickChat
        )}
      </div>
    </div>
  );
}
