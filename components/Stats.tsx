"use client";

import { Analytics, type BeforeSendEvent } from "@vercel/analytics/next";
import { isIgnored } from "@/lib/stats";

function beforeSend(event: BeforeSendEvent) {
  try {
    return isIgnored(window.location.search, window.localStorage) ? null : event;
  } catch {
    return event; // tarayıcı depolamaya izin vermiyor
  }
}

export const Stats = () => <Analytics beforeSend={beforeSend} />;
