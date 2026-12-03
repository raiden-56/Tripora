import { apiRequest } from "./client";

// --- Itinerary -------------------------------------------------------------------------

export type ItineraryKind =
  | "place"
  | "activity"
  | "food"
  | "transport"
  | "stay"
  | "note";

export const ITINERARY_KINDS: ItineraryKind[] = [
  "activity",
  "place",
  "food",
  "transport",
  "stay",
  "note",
];

export interface ItineraryItem {
  id: number;
  tripId: string;
  dayNumber: number;
  kind: ItineraryKind;
  title: string;
  startTime: string | null;
  location: string | null;
  notes: string | null;
  orderIndex: number;
}

export interface ItineraryItemInput {
  dayNumber: number;
  kind: ItineraryKind;
  title: string;
  startTime?: string | null;
  location?: string | null;
  notes?: string | null;
}

interface BackendItineraryItem {
  id: number;
  trip_id: number;
  day_number: number;
  kind: ItineraryKind;
  title: string;
  start_time: string | null;
  location: string | null;
  notes: string | null;
  order_index: number;
}

function toItem(i: BackendItineraryItem): ItineraryItem {
  return {
    id: i.id,
    tripId: String(i.trip_id),
    dayNumber: i.day_number,
    kind: i.kind,
    title: i.title,
    startTime: i.start_time,
    location: i.location,
    notes: i.notes,
    orderIndex: i.order_index,
  };
}

/** Only sends the keys present on the input, so a PATCH leaves the rest alone.
 * Empty strings become null, which clears an optional field. */
function itemBody(input: Partial<ItineraryItemInput>) {
  const body: Record<string, unknown> = {};
  if (input.dayNumber !== undefined) body.day_number = input.dayNumber;
  if (input.kind !== undefined) body.kind = input.kind;
  if (input.title !== undefined) body.title = input.title.trim();
  if (input.startTime !== undefined) body.start_time = input.startTime || null;
  if (input.location !== undefined)
    body.location = input.location?.trim() || null;
  if (input.notes !== undefined) body.notes = input.notes?.trim() || null;
  return body;
}

const itineraryPath = (tripId: string) => `/api/v1/trips/${tripId}/itinerary`;

export async function listItinerary(tripId: string): Promise<ItineraryItem[]> {
  const result = await apiRequest<BackendItineraryItem[]>(itineraryPath(tripId));
  return result.map(toItem);
}

export async function addItineraryItem(
  tripId: string,
  input: ItineraryItemInput,
): Promise<ItineraryItem> {
  const result = await apiRequest<BackendItineraryItem>(itineraryPath(tripId), {
    method: "POST",
    body: itemBody(input),
  });
  return toItem(result);
}

export async function updateItineraryItem(
  tripId: string,
  itemId: number,
  patch: Partial<ItineraryItemInput>,
): Promise<ItineraryItem> {
  const result = await apiRequest<BackendItineraryItem>(
    `${itineraryPath(tripId)}/${itemId}`,
    { method: "PATCH", body: itemBody(patch) },
  );
  return toItem(result);
}

export async function deleteItineraryItem(
  tripId: string,
  itemId: number,
): Promise<void> {
  await apiRequest<void>(`${itineraryPath(tripId)}/${itemId}`, {
    method: "DELETE",
  });
}

export async function reorderItineraryDay(
  tripId: string,
  dayNumber: number,
  itemIds: number[],
): Promise<ItineraryItem[]> {
  const result = await apiRequest<BackendItineraryItem[]>(
    `${itineraryPath(tripId)}/days/${dayNumber}/order`,
    { method: "PUT", body: { item_ids: itemIds } },
  );
  return result.map(toItem);
}

export async function importPlanIntoItinerary(
  tripId: string,
  planId: string,
  replace: boolean,
): Promise<ItineraryItem[]> {
  const result = await apiRequest<BackendItineraryItem[]>(
    `${itineraryPath(tripId)}/import-plan`,
    { method: "POST", body: { plan_id: Number(planId), replace } },
  );
  return result.map(toItem);
}

// --- Packing ---------------------------------------------------------------------------

export type PackingTripType =
  | "beach"
  | "mountain"
  | "city"
  | "adventure"
  | "cultural"
  | "business";

export const PACKING_TRIP_TYPES: PackingTripType[] = [
  "beach",
  "mountain",
  "city",
  "adventure",
  "cultural",
  "business",
];

export interface PackingItem {
  id: number;
  tripId: string;
  category: string;
  label: string;
  quantity: number;
  packed: boolean;
  orderIndex: number;
}

interface BackendPackingItem {
  id: number;
  trip_id: number;
  category: string;
  label: string;
  quantity: number;
  packed: boolean;
  order_index: number;
}

function toPacking(i: BackendPackingItem): PackingItem {
  return {
    id: i.id,
    tripId: String(i.trip_id),
    category: i.category,
    label: i.label,
    quantity: i.quantity,
    packed: i.packed,
    orderIndex: i.order_index,
  };
}

const packingPath = (tripId: string) => `/api/v1/trips/${tripId}/packing`;

export async function listPacking(tripId: string): Promise<PackingItem[]> {
  const result = await apiRequest<BackendPackingItem[]>(packingPath(tripId));
  return result.map(toPacking);
}

export async function addPackingItem(
  tripId: string,
  input: { category: string; label: string; quantity: number },
): Promise<PackingItem> {
  const result = await apiRequest<BackendPackingItem>(packingPath(tripId), {
    method: "POST",
    body: input,
  });
  return toPacking(result);
}

export async function updatePackingItem(
  tripId: string,
  itemId: number,
  patch: Partial<Pick<PackingItem, "category" | "label" | "quantity" | "packed">>,
): Promise<PackingItem> {
  const result = await apiRequest<BackendPackingItem>(
    `${packingPath(tripId)}/${itemId}`,
    { method: "PATCH", body: patch },
  );
  return toPacking(result);
}

export async function deletePackingItem(
  tripId: string,
  itemId: number,
): Promise<void> {
  await apiRequest<void>(`${packingPath(tripId)}/${itemId}`, {
    method: "DELETE",
  });
}

export async function generatePacking(
  tripId: string,
  tripTypes: PackingTripType[],
  replace: boolean,
): Promise<PackingItem[]> {
  const result = await apiRequest<BackendPackingItem[]>(
    `${packingPath(tripId)}/generate`,
    { method: "POST", body: { trip_types: tripTypes, replace } },
  );
  return result.map(toPacking);
}

export async function unpackAll(tripId: string): Promise<PackingItem[]> {
  const result = await apiRequest<BackendPackingItem[]>(
    `${packingPath(tripId)}/unpack-all`,
    { method: "POST" },
  );
  return result.map(toPacking);
}
