// What the device keeps for offline use (ADR-0163), fetched while online: the start page, the medications and
// supplements with the plan of the next days, the values, the analyses, today's diary, own values. Every answer is
// sealed by copy.ts as it arrives; pages opened online (a value, a result) are kept as well.

import type { QueryClient } from "@tanstack/react-query";
import { overviewQuery } from "../../features/analysis/api";
import { todayQuery } from "../../features/diary/api";
import { startQuery } from "../../features/home/api";
import { medsQuery } from "../../features/meds/api";
import { ownQuery } from "../../features/own/api";
import { valuesQuery } from "../../features/values/api";
import { keepZone } from "./copy";

export async function refreshPackage(client: QueryClient): Promise<void> {
  // fetched even when fresh: the copy is to be today's
  const fresh = { staleTime: 0 };
  await Promise.allSettled([
    keepZone(),
    client.fetchQuery({ ...startQuery(), ...fresh }),
    client.fetchQuery({ ...medsQuery("medication"), ...fresh }),
    client.fetchQuery({ ...medsQuery("supplement"), ...fresh }),
    client.fetchQuery({ ...valuesQuery(), ...fresh }),
    client.fetchQuery({ ...overviewQuery(), ...fresh }),
    client.fetchQuery({ ...todayQuery(), ...fresh }),
    client.fetchQuery({ ...ownQuery(), ...fresh }),
  ]);
}
