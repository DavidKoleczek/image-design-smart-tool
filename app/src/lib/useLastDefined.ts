import { useState } from "react";

/** Keeps the last non-null value so a closing dialog can finish its exit transition without losing its content. */
export function useLastDefined<T>(value: T | null): T | null {
  const [kept, setKept] = useState<T | null>(value);
  if (value !== null && value !== kept) {
    setKept(value);
  }
  return value ?? kept;
}
