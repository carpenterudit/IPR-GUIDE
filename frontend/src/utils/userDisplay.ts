import type { UserPublic } from "../types/api";

type UserLike = Partial<UserPublic> & {
  firstName?: string | null;
  first_name?: string | null;
  fullName?: string | null;
  full_name?: string | null;
  displayName?: string | null;
  username?: string | null;
};

export function getUserDisplayName(user: UserLike | null | undefined): string {
  if (!user) return "";
  const candidates = [
    user.name,
    user.fullName,
    user.full_name,
    user.displayName,
    user.firstName,
    user.first_name,
    user.username,
  ];
  const resolved = candidates.find(
    (value): value is string => typeof value === "string" && value.trim().length > 0
  );
  return resolved ? resolved.trim() : "";
}

export function getUserFirstName(user: UserLike | null | undefined): string {
  const full = getUserDisplayName(user);
  if (!full) return "";
  return full.split(/\s+/)[0] ?? "";
}

export function getUserGreeting(user: UserLike | null | undefined): string {
  const firstName = getUserFirstName(user);
  return firstName ? `Hello, ${firstName}.` : "Hello.";
}

export function getUserInitials(user: UserLike | null | undefined): string {
  const full = getUserDisplayName(user);
  if (!full) return "IP";
  const parts = full.split(/\s+/).filter(Boolean);
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return `${parts[0][0] ?? ""}${parts[parts.length - 1][0] ?? ""}`.toUpperCase();
}

export function formatEditorialDate(date: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  })
    .format(date)
    .toUpperCase();
}
