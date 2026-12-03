import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import {
  BedDouble,
  Bus,
  ChevronDown,
  ChevronUp,
  Clock,
  Compass,
  Import,
  Loader2,
  MapPin,
  Pencil,
  Plus,
  Route,
  StickyNote,
  Trash2,
  Utensils,
} from "lucide-react";
import { useAppStore } from "../../store/useAppStore";
import { EmptyState } from "../common/EmptyState";
import { ApiError } from "../../api/client";
import * as planningApi from "../../api/tripPlanning.api";
import * as plannerApi from "../../api/planner.api";
import type {
  ItineraryItem,
  ItineraryItemInput,
  ItineraryKind,
} from "../../api/tripPlanning.api";
import type { TripPlan } from "../../api/planner.api";
import type { Trip } from "../../types";

const inputClass =
  "w-full px-3 py-2 rounded-lg border border-ink/12 dark:border-white/15 bg-transparent text-sm outline-none focus:border-forest-400";

const KIND_ICON: Record<ItineraryKind, ReactNode> = {
  activity: <Compass size={14} />,
  place: <MapPin size={14} />,
  food: <Utensils size={14} />,
  transport: <Bus size={14} />,
  stay: <BedDouble size={14} />,
  note: <StickyNote size={14} />,
};

function errorMessage(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

function tripDayCount(trip: Trip) {
  const start = new Date(`${trip.startDate}T00:00:00`);
  const end = new Date(`${trip.endDate}T00:00:00`);
  return Math.max(1, Math.round((end.getTime() - start.getTime()) / 86400000) + 1);
}

function dayDate(trip: Trip, dayNumber: number) {
  const d = new Date(`${trip.startDate}T00:00:00`);
  d.setDate(d.getDate() + dayNumber - 1);
  return d.toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

function sortItems(items: ItineraryItem[]) {
  return [...items].sort(
    (a, b) =>
      a.dayNumber - b.dayNumber || a.orderIndex - b.orderIndex || a.id - b.id,
  );
}

export function TripItineraryTab({ trip }: { trip: Trip }) {
  const pushToast = useAppStore((s) => s.pushToast);
  const canEdit = trip.role !== "viewer";
  const dayCount = tripDayCount(trip);

  const [items, setItems] = useState<ItineraryItem[]>([]);
  const [loading, setLoading] = useState(true);
  // `${day}` → adding to that day; `edit-${id}` → editing that item.
  const [formKey, setFormKey] = useState<string | null>(null);
  const [showImport, setShowImport] = useState(false);

  useEffect(() => {
    let cancelled = false;
    planningApi
      .listItinerary(trip.id)
      .then((data) => !cancelled && setItems(sortItems(data)))
      .catch(() => pushToast("Could not load the itinerary.", "error"))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [trip.id, pushToast]);

  const byDay = useMemo(() => {
    const map = new Map<number, ItineraryItem[]>();
    for (const item of items) {
      map.set(item.dayNumber, [...(map.get(item.dayNumber) ?? []), item]);
    }
    return map;
  }, [items]);

  const outsideDays = [...byDay.keys()].filter((d) => d > dayCount).sort((a, b) => a - b);

  const save = async (input: ItineraryItemInput, editing?: ItineraryItem) => {
    try {
      if (editing) {
        const updated = await planningApi.updateItineraryItem(trip.id, editing.id, input);
        setItems((prev) => sortItems(prev.map((i) => (i.id === updated.id ? updated : i))));
      } else {
        const created = await planningApi.addItineraryItem(trip.id, input);
        setItems((prev) => sortItems([...prev, created]));
      }
      setFormKey(null);
    } catch (err) {
      pushToast(errorMessage(err, "Could not save this item."), "error");
    }
  };

  const remove = async (item: ItineraryItem) => {
    if (!window.confirm(`Remove "${item.title}" from the itinerary?`)) return;
    try {
      await planningApi.deleteItineraryItem(trip.id, item.id);
      setItems((prev) => prev.filter((i) => i.id !== item.id));
    } catch (err) {
      pushToast(errorMessage(err, "Could not remove this item."), "error");
    }
  };

  const move = async (item: ItineraryItem, direction: -1 | 1) => {
    const day = byDay.get(item.dayNumber) ?? [];
    const index = day.findIndex((i) => i.id === item.id);
    const target = index + direction;
    if (target < 0 || target >= day.length) return;
    const ids = day.map((i) => i.id);
    [ids[index], ids[target]] = [ids[target], ids[index]];

    const previous = items;
    setItems((prev) =>
      sortItems(
        prev.map((i) =>
          i.dayNumber === item.dayNumber && ids.includes(i.id)
            ? { ...i, orderIndex: ids.indexOf(i.id) }
            : i,
        ),
      ),
    );
    try {
      setItems(sortItems(await planningApi.reorderItineraryDay(trip.id, item.dayNumber, ids)));
    } catch (err) {
      setItems(previous);
      pushToast(errorMessage(err, "Could not reorder."), "error");
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-10 text-ink-soft">
        <Loader2 size={18} className="animate-spin" />
      </div>
    );
  }

  const renderDay = (dayNumber: number, outside = false) => {
    const dayItems = byDay.get(dayNumber) ?? [];
    return (
      <section key={dayNumber} className="flex gap-3">
        <div
          className={`shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold ${outside ? "bg-coral-500/15 text-coral-500" : "bg-forest-50 dark:bg-white/10 text-forest-600 dark:text-forest-400"}`}
        >
          {dayNumber}
        </div>
        <div className="flex-1 min-w-0 pb-4 border-b border-ink/8 dark:border-white/10">
          <div className="flex items-center justify-between gap-2 mb-2 min-h-8">
            <p className="text-sm font-semibold">
              Day {dayNumber}
              <span className="font-normal text-ink-soft dark:text-white/50">
                {" · "}
                {outside ? "outside the trip dates" : dayDate(trip, dayNumber)}
              </span>
            </p>
            {canEdit && !outside && formKey !== String(dayNumber) && (
              <button
                onClick={() => setFormKey(String(dayNumber))}
                className="flex items-center gap-1 text-xs font-semibold text-forest-600 dark:text-forest-400 hover:underline"
              >
                <Plus size={12} /> Add
              </button>
            )}
          </div>

          {dayItems.length === 0 && formKey !== String(dayNumber) && (
            <p className="text-xs text-ink-soft dark:text-white/40">Nothing planned yet.</p>
          )}

          <ul className="flex flex-col gap-1.5">
            {dayItems.map((item, index) =>
              formKey === `edit-${item.id}` ? (
                <li key={item.id}>
                  <ItemForm
                    dayCount={dayCount}
                    initial={item}
                    onCancel={() => setFormKey(null)}
                    onSave={(input) => save(input, item)}
                  />
                </li>
              ) : (
                <li
                  key={item.id}
                  className="group flex items-start gap-2.5 p-2.5 rounded-xl border border-ink/8 dark:border-white/10"
                >
                  <span className="mt-0.5 text-forest-500 shrink-0" title={item.kind}>
                    {KIND_ICON[item.kind]}
                  </span>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium break-words">
                      {item.startTime && (
                        <span className="inline-flex items-center gap-1 mr-1.5 text-xs font-semibold text-ink-soft dark:text-white/50">
                          <Clock size={11} />
                          {item.startTime}
                        </span>
                      )}
                      {item.title}
                    </p>
                    {item.location && (
                      <p className="text-xs text-ink-soft dark:text-white/50 flex items-center gap-1 mt-0.5">
                        <MapPin size={10} /> {item.location}
                      </p>
                    )}
                    {item.notes && (
                      <p className="text-xs text-ink-soft dark:text-white/50 mt-0.5 whitespace-pre-line">
                        {item.notes}
                      </p>
                    )}
                  </div>
                  {canEdit && (
                    <div className="flex items-center gap-0.5 shrink-0 text-ink-soft dark:text-white/50">
                      <IconButton
                        label="Move up"
                        disabled={index === 0}
                        onClick={() => move(item, -1)}
                      >
                        <ChevronUp size={14} />
                      </IconButton>
                      <IconButton
                        label="Move down"
                        disabled={index === dayItems.length - 1}
                        onClick={() => move(item, 1)}
                      >
                        <ChevronDown size={14} />
                      </IconButton>
                      <IconButton label="Edit" onClick={() => setFormKey(`edit-${item.id}`)}>
                        <Pencil size={13} />
                      </IconButton>
                      <IconButton label="Remove" danger onClick={() => remove(item)}>
                        <Trash2 size={13} />
                      </IconButton>
                    </div>
                  )}
                </li>
              ),
            )}
          </ul>

          {formKey === String(dayNumber) && (
            <div className="mt-2">
              <ItemForm
                dayCount={dayCount}
                initialDay={dayNumber}
                onCancel={() => setFormKey(null)}
                onSave={(input) => save(input)}
              />
            </div>
          )}
        </div>
      </section>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-xs text-ink-soft dark:text-white/50">
          <Route size={14} className="text-forest-500" />
          {dayCount} day{dayCount === 1 ? "" : "s"} · {items.length} item
          {items.length === 1 ? "" : "s"}
        </p>
        {canEdit && (
          <button
            onClick={() => setShowImport((v) => !v)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border border-ink/12 dark:border-white/15 hover:bg-ink/5 dark:hover:bg-white/5"
          >
            <Import size={12} /> Import from Planner
          </button>
        )}
      </div>

      {showImport && (
        <ImportPlanPanel
          trip={trip}
          dayCount={dayCount}
          hasItems={items.length > 0}
          onImported={(data) => {
            setItems(sortItems(data));
            setShowImport(false);
            pushToast("Plan added to the itinerary.", "success");
          }}
        />
      )}

      {items.length === 0 && formKey === null && !showImport && (
        <EmptyState
          compact
          icon={<Route size={20} />}
          title="No itinerary yet"
          description={
            canEdit
              ? "Add stops day by day, or import a plan you generated in the Trip Planner."
              : "The trip owner hasn't planned any days yet."
          }
          actionLabel={canEdit ? "Add to day 1" : undefined}
          onAction={canEdit ? () => setFormKey("1") : undefined}
        />
      )}

      {(items.length > 0 || formKey !== null) && (
        <div className="flex flex-col gap-4">
          {Array.from({ length: dayCount }, (_, i) => renderDay(i + 1))}
          {outsideDays.map((d) => renderDay(d, true))}
        </div>
      )}
    </div>
  );
}

function IconButton({
  label,
  onClick,
  disabled,
  danger,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className={`w-7 h-7 rounded-md flex items-center justify-center transition disabled:opacity-30 disabled:pointer-events-none hover:bg-ink/5 dark:hover:bg-white/10 ${danger ? "hover:text-coral-500" : "hover:text-ink dark:hover:text-white"}`}
    >
      {children}
    </button>
  );
}

function ItemForm({
  dayCount,
  initial,
  initialDay,
  onSave,
  onCancel,
}: {
  dayCount: number;
  initial?: ItineraryItem;
  initialDay?: number;
  onSave: (input: ItineraryItemInput) => Promise<void>;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [kind, setKind] = useState<ItineraryKind>(initial?.kind ?? "activity");
  const [day, setDay] = useState(initial?.dayNumber ?? initialDay ?? 1);
  const [startTime, setStartTime] = useState(initial?.startTime ?? "");
  const [location, setLocation] = useState(initial?.location ?? "");
  const [notes, setNotes] = useState(initial?.notes ?? "");
  const [saving, setSaving] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setSaving(true);
    await onSave({ title, kind, dayNumber: day, startTime, location, notes });
    setSaving(false);
  };

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-2 p-3 rounded-xl border border-forest-400/50 bg-forest-50/40 dark:bg-white/5"
    >
      <input
        autoFocus
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        placeholder="What's the plan? e.g. Abbey Falls"
        maxLength={200}
        className={inputClass}
        aria-label="Title"
      />
      <div className="grid grid-cols-3 gap-2">
        <select
          value={kind}
          onChange={(e) => setKind(e.target.value as ItineraryKind)}
          className={`${inputClass} capitalize`}
          aria-label="Type"
        >
          {planningApi.ITINERARY_KINDS.map((k) => (
            <option key={k} value={k} className="capitalize">
              {k}
            </option>
          ))}
        </select>
        <input
          type="time"
          value={startTime}
          onChange={(e) => setStartTime(e.target.value)}
          className={inputClass}
          aria-label="Start time"
        />
        <select
          value={day}
          onChange={(e) => setDay(Number(e.target.value))}
          className={inputClass}
          aria-label="Day"
        >
          {Array.from({ length: Math.max(dayCount, day) }, (_, i) => (
            <option key={i + 1} value={i + 1}>
              Day {i + 1}
            </option>
          ))}
        </select>
      </div>
      <input
        value={location}
        onChange={(e) => setLocation(e.target.value)}
        placeholder="Location (optional)"
        maxLength={200}
        className={inputClass}
        aria-label="Location"
      />
      <textarea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        placeholder="Notes (optional)"
        maxLength={2000}
        rows={2}
        className={`${inputClass} resize-none`}
        aria-label="Notes"
      />
      <div className="flex justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold text-ink-soft hover:bg-ink/5 dark:hover:bg-white/10"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={saving || !title.trim()}
          className="px-3 py-1.5 rounded-lg bg-ink text-white dark:bg-white dark:text-ink text-xs font-semibold disabled:opacity-50"
        >
          {saving ? "Saving…" : initial ? "Save" : "Add"}
        </button>
      </div>
    </form>
  );
}

function ImportPlanPanel({
  trip,
  dayCount,
  hasItems,
  onImported,
}: {
  trip: Trip;
  dayCount: number;
  hasItems: boolean;
  onImported: (items: ItineraryItem[]) => void;
}) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [plans, setPlans] = useState<TripPlan[] | null>(null);
  const [planId, setPlanId] = useState("");
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    plannerApi
      .listPlans()
      .then((data) => {
        setPlans(data);
        const fit = data.find((p) => p.days <= dayCount);
        if (fit) setPlanId(fit.id);
      })
      .catch(() => setPlans([]));
  }, [dayCount]);

  const submit = async () => {
    if (!planId) return;
    setBusy(true);
    try {
      onImported(await planningApi.importPlanIntoItinerary(trip.id, planId, replace));
    } catch (err) {
      pushToast(errorMessage(err, "Could not import this plan."), "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-3.5 rounded-xl border border-ink/8 dark:border-white/10 flex flex-col gap-2.5">
      {plans === null ? (
        <Loader2 size={16} className="animate-spin text-ink-soft mx-auto" />
      ) : plans.length === 0 ? (
        <p className="text-xs text-ink-soft dark:text-white/50">
          You haven't generated any plans yet. Create one in the Trip Planner first.
        </p>
      ) : (
        <>
          <select
            value={planId}
            onChange={(e) => setPlanId(e.target.value)}
            className={inputClass}
            aria-label="Plan to import"
          >
            <option value="" disabled>
              Choose a plan…
            </option>
            {plans.map((p) => (
              <option key={p.id} value={p.id} disabled={p.days > dayCount}>
                {p.origin} → {p.destinationName} · {p.days} day{p.days === 1 ? "" : "s"}
                {p.days > dayCount ? " (longer than this trip)" : ""}
              </option>
            ))}
          </select>
          {hasItems && (
            <label className="flex items-center gap-2 text-xs text-ink-soft dark:text-white/60">
              <input
                type="checkbox"
                checked={replace}
                onChange={(e) => setReplace(e.target.checked)}
              />
              Replace the current itinerary instead of adding to it
            </label>
          )}
          <button
            onClick={submit}
            disabled={!planId || busy}
            className="self-end px-3 py-1.5 rounded-lg bg-ink text-white dark:bg-white dark:text-ink text-xs font-semibold disabled:opacity-50"
          >
            {busy ? "Importing…" : "Import plan"}
          </button>
        </>
      )}
    </div>
  );
}
