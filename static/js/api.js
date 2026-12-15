// Requests to this app's own read-only API. The page never calls openFDA.

import { recordsQuery } from "./format.js";

const TIMEOUT_MS = 10_000;

/** A failure with a sentence fit to show a visitor. */
export class ApiError extends Error {}

async function getJSON(path, signal) {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  const combined = signal ? AbortSignal.any([signal, timeout]) : timeout;
  let response;
  try {
    response = await fetch(path, { signal: combined, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error; // replaced by a newer request: not a failure to show
    if (timeout.aborted) throw new ApiError("The server took too long to answer.");
    throw new ApiError("Could not reach the server. Check your connection.");
  }
  if (response.status === 404) throw new ApiError("That device type is not in this study.");
  if (!response.ok) throw new ApiError(`The server could not return the data (error ${response.status}).`);
  try {
    return await response.json();
  } catch {
    throw new ApiError("The server sent data this page could not read.");
  }
}

export const getProductCodes = (signal) => getJSON("/api/product-codes", signal);

export const getExamples = (code, limit, signal) =>
  getJSON(`/api/product-codes/${encodeURIComponent(code)}/examples?limit=${limit}`, signal);

export const getCompanies = (code, limit, signal) =>
  getJSON(`/api/product-codes/${encodeURIComponent(code)}/companies?limit=${limit}`, signal);

export const getRecords = (code, state, signal) =>
  getJSON(`/api/product-codes/${encodeURIComponent(code)}/records?${recordsQuery(state)}`, signal);
