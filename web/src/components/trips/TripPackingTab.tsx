import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Check, Loader2, Luggage, RotateCcw, Sparkles, Trash2 } from "lucide-react";
import { useAppStore } from "../../store/useAppStore";
import { EmptyState } from "../common/EmptyState";
import { ApiError } from "../../api/client";
import * as planningApi from "../../api/tripPlanning.api";
import type { PackingItem, PackingTripType } from "../../api/tripPlanning.api";
import type { Trip } from "../../types";

const inputClass =
  "w-full px-3 py-2 rounded-lg border border-ink/12 dark:border-white/15 bg-transparent text-sm outline-none focus:border-forest-400";

const DEFAULT_CATEGORIES = [
  "Clothing",
  "Toiletries",
  "Electronics",
  "Documents",
  "Footwear",
  "Accessories",
  "Health",
  "Other",
];

function errorMessage(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

export function TripPackingTab({ trip }: { trip: Trip }) {
  const pushToast = useAppStore((s) => s.pushToast);
  const canEdit = trip.role !== "viewer";

  const [items, setItems] = useState<PackingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [showSuggest, setShowSuggest] = useState(false);

  useEffect(() => {
    let cancelled = false;
    planningApi
      .listPacking(trip.id)
      .then((data) => !cancelled && setItems(data))
      .catch(() => pushToast("Could not load the packing list.", "error"))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [trip.id, pushToast]);

  const groups = useMemo(() => {
    const map = new Map<string, PackingItem[]>();
    for (const item of items) {
      map.set(item.category, [...(map.get(item.category) ?? []), item]);
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [items]);

  const categories = useMemo(
    () => [...new Set([...DEFAULT_CATEGORIES, ...items.map((i) => i.category)])],
    [items],
  );

  const packedCount = items.filter((i) => i.packed).length;
  const percent = items.length ? Math.round((packedCount / items.length) * 100) : 0;

  const toggle = async (item: PackingItem) => {
    if (!canEdit) return;
    setItems((prev) => prev.map((i) => (i.id === item.id ? { ...i, packed: !i.packed } : i)));
    try {
      await planningApi.updatePackingItem(trip.id, item.id, { packed: !item.packed });
    } catch (err) {
      setItems((prev) => prev.map((i) => (i.id === item.id ? { ...i, packed: item.packed } : i)));
      pushToast(errorMessage(err, "Could not update this item."), "error");
    }
  };

  const remove = async (item: PackingItem) => {
    const previous = items;
    setItems((prev) => prev.filter((i) => i.id !== item.id));
    try {
      await planningApi.deletePackingItem(trip.id, item.id);
    } catch (err) {
      setItems(previous);
      pushToast(errorMessage(err, "Could not remove this item."), "error");
    }
  };

  const unpack = async () => {
    try {
      setItems(await planningApi.unpackAll(trip.id));
    } catch (err) {
      pushToast(errorMessage(err, "Could not reset the list."), "error");
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-10 text-ink-soft">
        <Loader2 size={18} className="animate-spin" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {items.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <p className="flex items-center gap-1.5 text-xs text-ink-soft dark:text-white/50">
              <Luggage size={14} className="text-forest-500" />
              {packedCount}/{items.length} packed
            </p>
            {canEdit && (
              <div className="flex items-center gap-3">
                {packedCount > 0 && (
                  <button
                    onClick={unpack}
                    className="flex items-center gap-1 text-xs font-semibold text-ink-soft dark:text-white/50 hover:text-ink dark:hover:text-white"
                  >
                    <RotateCcw size={11} /> Unpack all
                  </button>
                )}
                <button
                  onClick={() => setShowSuggest((v) => !v)}
                  className="flex items-center gap-1 text-xs font-semibold text-forest-600 dark:text-forest-400 hover:underline"
                >
                  <Sparkles size={11} /> Suggest items
                </button>
              </div>
            )}
          </div>
          <div
            className="h-2 rounded-full bg-ink/8 dark:bg-white/10 overflow-hidden"
            role="progressbar"
            aria-valuenow={percent}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Packing progress"
          >
            <div
              className="h-full rounded-full bg-forest-500 transition-all duration-300"
              style={{ width: `${percent}%` }}
            />
          </div>
        </div>
      )}

      {(showSuggest || (items.length === 0 && canEdit)) && (
        <SuggestPanel
          trip={trip}
          hasItems={items.length > 0}
          onGenerated={(data) => {
            setItems(data);
            setShowSuggest(false);
          }}
        />
      )}

      {items.length === 0 && !canEdit && (
        <EmptyState
          compact
          icon={<Luggage size={20} />}
          title="No packing list yet"
          description="The trip owner hasn't started a packing list."
        />
      )}

      {groups.map(([category, groupItems]) => {
        const done = groupItems.filter((i) => i.packed).length;
        return (
          <section key={category}>
            <p className="text-xs font-semibold text-ink-soft dark:text-white/50 mb-1.5">
              {category}{" "}
              <span className="font-normal">
                · {done}/{groupItems.length}
              </span>
            </p>
            <ul className="flex flex-col gap-1.5">
              {groupItems.map((item) => (
                <li
                  key={item.id}
                  className="flex items-center gap-2 pr-1 rounded-xl border border-ink/8 dark:border-white/10"
                >
                  <button
                    type="button"
                    onClick={() => toggle(item)}
                    disabled={!canEdit}
                    aria-pressed={item.packed}
                    className="flex-1 min-w-0 flex items-center gap-3 p-2.5 text-left disabled:cursor-default"
                  >
                    <span
                      className={`w-5 h-5 rounded-md flex items-center justify-center border shrink-0 transition ${item.packed ? "bg-forest-500 border-forest-500" : "border-ink/25 dark:border-white/25"}`}
                    >
                      {item.packed && <Check size={12} className="text-white" />}
                    </span>
                    <span
                      className={`text-sm truncate ${item.packed ? "line-through text-ink-soft dark:text-white/40" : ""}`}
                    >
                      {item.label}
                    </span>
                    {item.quantity > 1 && (
                      <span className="text-xs text-ink-soft dark:text-white/50 shrink-0">
                        ×{item.quantity}
                      </span>
                    )}
                  </button>
                  {canEdit && (
                    <button
                      type="button"
                      onClick={() => remove(item)}
                      aria-label={`Remove ${item.label}`}
                      title="Remove"
                      className="w-7 h-7 rounded-md flex items-center justify-center text-ink-soft dark:text-white/50 hover:text-coral-500 hover:bg-ink/5 dark:hover:bg-white/10 shrink-0"
                    >
                      <Trash2 size={13} />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </section>
        );
      })}

      {canEdit && (
        <AddItemForm
          categories={categories}
          onAdd={async (input) => {
            try {
              const created = await planningApi.addPackingItem(trip.id, input);
              setItems((prev) => [...prev, created]);
              return true;
            } catch (err) {
              pushToast(errorMessage(err, "Could not add this item."), "error");
              return false;
            }
          }}
        />
      )}
    </div>
  );
}

function SuggestPanel({
  trip,
  hasItems,
  onGenerated,
}: {
  trip: Trip;
  hasItems: boolean;
  onGenerated: (items: PackingItem[]) => void;
}) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [types, setTypes] = useState<PackingTripType[]>([]);
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);

  const toggleType = (t: PackingTripType) =>
    setTypes((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));

  const generate = async () => {
    setBusy(true);
    try {
      const data = await planningApi.generatePacking(trip.id, types, replace);
      onGenerated(data);
      pushToast("Packing list updated.", "success");
    } catch (err) {
      pushToast(errorMessage(err, "Could not generate suggestions."), "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-3.5 rounded-xl border border-ink/8 dark:border-white/10 flex flex-col gap-2.5">
      <div>
        <p className="text-sm font-medium">
          {hasItems ? "Suggest more items" : "Start with a suggested packing list"}
        </p>
        <p className="text-xs text-ink-soft dark:text-white/50">
          Based on the trip length. Pick the kind of trip, or leave it blank and we'll guess
          from your destinations.
        </p>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {planningApi.PACKING_TRIP_TYPES.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => toggleType(t)}
            aria-pressed={types.includes(t)}
            className={`px-3 py-1 rounded-full text-xs font-medium capitalize border transition ${types.includes(t) ? "bg-forest-500 border-forest-500 text-white" : "border-ink/12 dark:border-white/15 hover:border-forest-400"}`}
          >
            {t}
          </button>
        ))}
      </div>
      {hasItems && (
        <label className="flex items-center gap-2 text-xs text-ink-soft dark:text-white/60">
          <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} />
          Replace my current list (otherwise only missing items are added)
        </label>
      )}
      <button
        onClick={generate}
        disabled={busy}
        className="self-end flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-ink text-white dark:bg-white dark:text-ink text-xs font-semibold disabled:opacity-50"
      >
        <Sparkles size={12} /> {busy ? "Generating…" : "Generate list"}
      </button>
    </div>
  );
}

function AddItemForm({
  categories,
  onAdd,
}: {
  categories: string[];
  onAdd: (input: { category: string; label: string; quantity: number }) => Promise<boolean>;
}) {
  const [label, setLabel] = useState("");
  const [category, setCategory] = useState("Other");
  const [quantity, setQuantity] = useState(1);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!label.trim()) return;
    const ok = await onAdd({ label: label.trim(), category: category.trim() || "Other", quantity });
    if (ok) {
      setLabel("");
      setQuantity(1);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-2 pt-1">
      <div className="flex gap-2">
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="Add an item…"
          maxLength={150}
          className={inputClass}
          aria-label="Item"
        />
        <input
          type="number"
          min={1}
          max={99}
          value={quantity}
          onChange={(e) => setQuantity(Math.min(99, Math.max(1, Number(e.target.value) || 1)))}
          className={`${inputClass} w-16 shrink-0`}
          aria-label="Quantity"
        />
      </div>
      <div className="flex gap-2">
        <input
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          list="packing-categories"
          maxLength={50}
          className={inputClass}
          aria-label="Category"
        />
        <datalist id="packing-categories">
          {categories.map((c) => (
            <option key={c} value={c} />
          ))}
        </datalist>
        <button
          type="submit"
          disabled={!label.trim()}
          className="px-3 py-2 rounded-lg bg-ink text-white dark:bg-white dark:text-ink text-xs font-semibold shrink-0 disabled:opacity-50"
        >
          Add
        </button>
      </div>
    </form>
  );
}
