
import { useEffect, useState } from "react";

import {
  ArrowRight,
  Building2,
  CheckCircle2,
  LoaderCircle,
  Plus,
} from "lucide-react";

import { useAuth } from "../context/useAuth.js";
import { apiRequest } from "../lib/api.js";

const initialFormData = {
  name: "",
  business_type: "",
  email: "",
  phone: "",
  address: "",
  country: "",
  currency: "KES",
};

function BusinessSetup({ onBusinessSelected }) {
  const { accessToken } = useAuth();

  const [businesses, setBusinesses] = useState([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [formData, setFormData] = useState(initialFormData);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadBusinesses() {
      setLoading(true);
      setError("");

      try {
        const data = await apiRequest("/businesses", {
          token: accessToken,
        });

        if (!isMounted) return;

        setBusinesses(data);

        if (data.length === 1) {
          onBusinessSelected(data[0]);
          return;
        }

        if (data.length > 1) {
          setSelectedBusinessId(data[0].id);
        }

        if (data.length === 0) {
          setShowCreateForm(true);
        }
      } catch (err) {
        if (isMounted) {
          setError(
            err.message || "Unable to load your businesses. Please try again."
          );
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    }

    loadBusinesses();

    return () => {
      isMounted = false;
    };
  }, [accessToken, onBusinessSelected]);

  function handleInputChange(event) {
    const { name, value } = event.target;

    setFormData((current) => ({
      ...current,
      [name]: value,
    }));
  }

  async function handleCreateBusiness(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    const payload = {
      ...formData,
      business_type: formData.business_type || null,
      email: formData.email || null,
      phone: formData.phone || null,
      address: formData.address || null,
      country: formData.country || null,
    };

    try {
      const business = await apiRequest("/businesses", {
        method: "POST",
        token: accessToken,
        body: payload,
      });

      setBusinesses((current) => [...current, business]);
      onBusinessSelected(business);
    } catch (err) {
      setError(
        err.message || "Unable to create your business. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  function handleContinue() {
    const business = businesses.find(
      (item) => item.id === selectedBusinessId
    );

    if (business) {
      onBusinessSelected(business);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100">
        <div className="text-center">
          <LoaderCircle
            size={36}
            className="mx-auto animate-spin text-blue-600"
          />
          <p className="mt-4 text-sm text-slate-500">
            Loading your businesses...
          </p>
        </div>
      </div>
    );
  }

  const inputClass =
    "w-full rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100";

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10">
      <div className="w-full max-w-xl">
        <div className="mb-8 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-600 text-white shadow-lg shadow-blue-600/20">
            <Building2 size={28} />
          </div>

          <h1 className="mt-4 text-3xl font-bold tracking-tight text-slate-900">
            StockPilot
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Your business workspace starts here.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          {showCreateForm ? (
            <>
              <div className="mb-7">
                <h2 className="text-2xl font-bold text-slate-900">
                  Create your business
                </h2>
                <p className="mt-2 text-sm text-slate-500">
                  Enter your business details to get started with StockPilot.
                </p>
              </div>

              <form onSubmit={handleCreateBusiness} className="space-y-5">
                <div>
                  <label
                    htmlFor="business-name"
                    className="mb-2 block text-sm font-medium text-slate-700"
                  >
                    Business name *
                  </label>
                  <input
                    id="business-name"
                    name="name"
                    type="text"
                    required
                    minLength={2}
                    maxLength={150}
                    value={formData.name}
                    onChange={handleInputChange}
                    placeholder="e.g. Thuku Electronics"
                    className={inputClass}
                  />
                </div>

                <div>
                  <label
                    htmlFor="business-type"
                    className="mb-2 block text-sm font-medium text-slate-700"
                  >
                    Business type
                  </label>
                  <select
                    id="business-type"
                    name="business_type"
                    value={formData.business_type}
                    onChange={handleInputChange}
                    className={inputClass}
                  >
                    <option value="">Select business type</option>
                    <option value="Retail">Retail</option>
                    <option value="Wholesale">Wholesale</option>
                    <option value="Electronics">Electronics</option>
                    <option value="Clothing">Clothing</option>
                    <option value="Supermarket">Supermarket</option>
                    <option value="Distribution">Distribution</option>
                    <option value="Other">Other</option>
                  </select>
                </div>

                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="business-email"
                      className="mb-2 block text-sm font-medium text-slate-700"
                    >
                      Business email
                    </label>
                    <input
                      id="business-email"
                      name="email"
                      type="email"
                      value={formData.email}
                      onChange={handleInputChange}
                      placeholder="business@example.com"
                      className={inputClass}
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="business-phone"
                      className="mb-2 block text-sm font-medium text-slate-700"
                    >
                      Phone number
                    </label>
                    <input
                      id="business-phone"
                      name="phone"
                      type="tel"
                      maxLength={30}
                      value={formData.phone}
                      onChange={handleInputChange}
                      placeholder="+254..."
                      className={inputClass}
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="business-address"
                    className="mb-2 block text-sm font-medium text-slate-700"
                  >
                    Business address
                  </label>
                  <input
                    id="business-address"
                    name="address"
                    type="text"
                    value={formData.address}
                    onChange={handleInputChange}
                    placeholder="Town, street or building"
                    className={inputClass}
                  />
                </div>

                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="business-country"
                      className="mb-2 block text-sm font-medium text-slate-700"
                    >
                      Country
                    </label>
                    <input
                      id="business-country"
                      name="country"
                      type="text"
                      maxLength={80}
                      value={formData.country}
                      onChange={handleInputChange}
                      placeholder="e.g. Kenya"
                      className={inputClass}
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="business-currency"
                      className="mb-2 block text-sm font-medium text-slate-700"
                    >
                      Currency *
                    </label>
                    <select
                      id="business-currency"
                      name="currency"
                      required
                      value={formData.currency}
                      onChange={handleInputChange}
                      className={inputClass}
                    >
                      <option value="KES">KES - Kenyan Shilling</option>
                      <option value="USD">USD - US Dollar</option>
                      <option value="EUR">EUR - Euro</option>
                      <option value="GBP">GBP - British Pound</option>
                      <option value="AED">AED - UAE Dirham</option>
                    </select>
                  </div>
                </div>

                {error && (
                  <div
                    role="alert"
                    className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
                  >
                    {error}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {submitting ? (
                    <>
                      <LoaderCircle size={18} className="animate-spin" />
                      Creating business...
                    </>
                  ) : (
                    <>
                      Create business
                      <ArrowRight size={18} />
                    </>
                  )}
                </button>
              </form>
            </>
          ) : (
            <>
              <div className="mb-7">
                <h2 className="text-2xl font-bold text-slate-900">
                  Select your business
                </h2>
                <p className="mt-2 text-sm text-slate-500">
                  Choose the business workspace you want to access.
                </p>
              </div>

              <div className="space-y-3">
                {businesses.map((business) => {
                  const selected = selectedBusinessId === business.id;

                  return (
                    <button
                      key={business.id}
                      type="button"
                      onClick={() => setSelectedBusinessId(business.id)}
                      className={`flex w-full items-center gap-4 rounded-xl border p-4 text-left transition ${
                        selected
                          ? "border-blue-500 bg-blue-50"
                          : "border-slate-200 hover:border-slate-300 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-100 text-blue-600">
                        <Building2 size={21} />
                      </div>

                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-slate-900">
                          {business.name}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          {business.role} · {business.currency}
                        </p>
                      </div>

                      {selected && (
                        <CheckCircle2
                          size={21}
                          className="shrink-0 text-blue-600"
                        />
                      )}
                    </button>
                  );
                })}
              </div>

              {error && (
                <div
                  role="alert"
                  className="mt-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
                >
                  {error}
                </div>
              )}

              <button
                type="button"
                onClick={handleContinue}
                disabled={!selectedBusinessId}
                className="mt-6 flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Continue to dashboard
                <ArrowRight size={18} />
              </button>

              <button
                type="button"
                onClick={() => {
                  setError("");
                  setShowCreateForm(true);
                }}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg px-4 py-3 text-sm font-semibold text-blue-600 transition hover:bg-blue-50"
              >
                <Plus size={18} />
                Add another business
              </button>
            </>
          )}
        </div>

        <p className="mt-6 text-center text-xs text-slate-400">
          © 2026 StockPilot. All rights reserved.
        </p>
      </div>
    </div>
  );
}

export default BusinessSetup;
