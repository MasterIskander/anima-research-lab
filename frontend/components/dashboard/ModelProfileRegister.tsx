import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getModelProfiles } from "@/lib/api";
import {
  configurationText,
  emptyProfilesText,
  profileLoadErrorText,
  profileMeaningNote,
  profileStatusLabel,
  profilesShareModel,
  sharedModelNote,
} from "@/lib/profiles";

export async function ModelProfileRegister() {
  const result = await getModelProfiles();
  const shared = result.ok && profilesShareModel(result.items);

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Model Profiles</h1>
        <p className="mt-3 text-sm leading-6 text-muted">{profileMeaningNote}</p>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{profileLoadErrorText}</p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{emptyProfilesText}</p>
        </div>
      ) : null}
      {shared ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{sharedModelNote}</p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((profile) => (
            <RuledCell key={profile.id}>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="max-w-2xl">
                  <h2 className="text-lg font-medium tracking-tight text-foreground">
                    {profile.display_name}
                  </h2>
                  <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    {profile.profile_key} · version {profile.version}
                    {profile.is_default ? " · default" : ""}
                  </p>
                  <p className="mt-2 text-sm text-muted">
                    {profile.agent.display_name} · {profile.agent.slug}
                  </p>
                  <p className="mt-2 text-sm text-muted">
                    {profile.provider_key} · {profile.model_key}
                  </p>
                  {profile.description ? (
                    <p className="mt-2 text-sm leading-6 text-muted">{profile.description}</p>
                  ) : null}
                  <pre className="mt-3 overflow-x-auto font-mono text-xs leading-5 text-quiet">
                    {configurationText(profile.configuration)}
                  </pre>
                  <p className="mt-3 text-sm text-quiet">Recorded {profile.created_at}</p>
                </div>
                <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                  {profileStatusLabel(profile.status)}
                </p>
              </div>
            </RuledCell>
          ))}
        </Ruled>
      ) : null}
    </div>
  );
}
