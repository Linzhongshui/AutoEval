import { useEffect, useState } from "react";
import { apiGetPage } from "../../shared/api";
import type { Config, Param, Profile } from "../evaluation/types";

export function useProfiles(enabled = true, mine = false) {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    const load = async () => {
      const rows: Config[] = [];
      let offset = 0;
      // 后端按版本分页；“只看我”必须分页前过滤，因此逐页读完再分组。
      for (let index = 0; index < 50; index += 1) {
        const page = await apiGetPage<Config[]>(
          `/test-configs?limit=200&offset=${offset}${mine ? "&mine=true" : ""}`,
          controller.signal,
        );
        rows.push(...page.data);
        if (page.next_offset == null) break;
        offset = page.next_offset;
      }
      return rows;
    };
    load()
      .then((rows) => {
        const grouped = new Map<string, Profile>();
        for (const item of rows) {
          const official = item.kind === "standard";
          const meta = {
            createdBy: item.created_by_name,
            createdAt: item.created_at,
            updatedAt: item.updated_at,
          };
          const existing = grouped.get(item.config_key);
          if (existing) {
            existing.versions.push(item.version_label);
            existing.data![item.version_label] = item.items as Record<string, Param>;
            existing.provenance![item.version_label] = { url: item.source_url, revision: item.source_revision, sha256: item.source_sha256 };
            existing.versionMeta![item.version_label] = meta;
          } else grouped.set(item.config_key, {
            id: item.config_key,
            name: item.display_name,
            source: official ? "标准仓库" : "后端持久化",
            official,
            persistedVersion: item.version,
            versions: [item.version_label],
            items: Object.keys(item.items),
            versionMeta: { [item.version_label]: meta },
            data: { [item.version_label]: item.items as Record<string, Param> },
            provenance: { [item.version_label]: { url: item.source_url, revision: item.source_revision, sha256: item.source_sha256 } },
          });
        }
        setProfiles([...grouped.values()]);
      }).catch(() => { if (!controller.signal.aborted) setProfiles([]); });
    return () => controller.abort();
  }, [enabled, mine]);
  return [profiles, setProfiles] as const;
}
