"use client";
// Karnataka TB blind-spot map: where fewer TB cases are notified per person than the state
// average. Built once from public data by data/blindspot/build_map.py (no back-end call and
// no patient data). A low ratio can mean missed TB or simply less TB: it shows where to look.

import { useState } from "react";

import { Panel } from "@/components/panel";
import { Pill } from "@/components/pill";
import map from "@/lib/karnataka-blindspots.json";
import { percent } from "@/lib/labels";
import { cn } from "@/lib/utils";

type District = (typeof map.districts)[number];

// Below 75% of the state's rate: red. Up to the state average: amber. Above it: teal.
function fillOf(d: District) {
  if (d.blind_spot) return "fill-alert";
  if (d.ratio < 1) return "fill-wait";
  return "fill-ok/70";
}

export function BlindSpotMap({ home }: { home: string }) {
  const [picked, setPicked] = useState<string>(home);
  const shown = map.districts.find((d) => d.district === picked) ?? map.districts[0];
  const worst = [...map.districts].sort((a, b) => a.ratio - b.ratio).slice(0, 5);

  return (
    <Panel
      title="Karnataka TB Blind Spots"
      subtitle={`Cases Notified per Person, Compared with the State Average (${map.state_rate_per_100k} per 100,000)`}
      right={<Pill tone="neutral">2018 Data · Public Sources</Pill>}
    >
      <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <svg
          viewBox={`0 0 ${map.width} ${map.height}`}
          className="mx-auto max-h-[520px] w-full"
          role="img"
          aria-label="Map of Karnataka districts coloured by TB notification compared with the state average"
        >
          {map.districts.map((d) => (
            <path
              key={d.district}
              d={d.path}
              className={cn(
                "stroke-background cursor-pointer stroke-[1.5] transition-opacity hover:opacity-80",
                fillOf(d),
                d.district === picked && "stroke-foreground stroke-[3]",
              )}
              onClick={() => setPicked(d.district)}
            >
              <title>{`${d.district}: ${percent(d.ratio)} of the expected cases`}</title>
            </path>
          ))}
        </svg>

        <div className="flex flex-col gap-4 text-sm">
          <div className="bg-accent rounded-xl p-4">
            <p className="text-lg font-semibold">
              {shown.district}
              {shown.district === home && <span className="text-muted-foreground font-normal"> · Your District</span>}
            </p>
            <p className="mt-1 text-3xl font-semibold tabular-nums">{percent(shown.ratio)}</p>
            <p className="text-muted-foreground">of the cases expected at the state average</p>
            <ul className="mt-3 flex flex-col gap-1">
              <li>
                {shown.notified_2018.toLocaleString("en-IN")} notified in 2018 · about{" "}
                {shown.expected.toLocaleString("en-IN")} expected
              </li>
              <li>{shown.rate_per_100k} per 100,000 people</li>
              <li>{percent(shown.private_share)} notified by private doctors</li>
            </ul>
            {shown.blind_spot && (
              <p className="text-alert mt-2 font-medium">Possible blind spot: well below the state average.</p>
            )}
          </div>

          <div>
            <p className="mb-1 font-medium">Lowest Five</p>
            <ol className="flex flex-col gap-0.5">
              {worst.map((d) => (
                <li key={d.district}>
                  <button className="hover:underline" onClick={() => setPicked(d.district)}>
                    {d.district} · {percent(d.ratio)}
                  </button>
                </li>
              ))}
            </ol>
          </div>

          <div className="flex flex-wrap gap-3 text-xs">
            <span className="flex items-center gap-1.5">
              <span className="bg-alert size-3 rounded-sm" /> Under 75%
            </span>
            <span className="flex items-center gap-1.5">
              <span className="bg-wait size-3 rounded-sm" /> 75–100%
            </span>
            <span className="flex items-center gap-1.5">
              <span className="bg-ok/70 size-3 rounded-sm" /> Above Average
            </span>
          </div>

          <div className="text-muted-foreground flex flex-col gap-1 text-xs">
            {map.caveats.map((c) => (
              <p key={c}>{c}</p>
            ))}
            <p>Sources: {map.sources.join("; ")}.</p>
          </div>
        </div>
      </div>
    </Panel>
  );
}
