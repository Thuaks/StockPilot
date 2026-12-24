
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Check,
  Edit2,
  LoaderCircle,
  Package,
  Plus,
  Search,
  Tag,
  X,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import { apiRequest } from '../lib/api'

function formatKES(value) {
  return `KES ${Number(value || 0).toLocaleString('en-KE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

function getErrorMessage(error) {
  return error?.message || 'Something went wrong. Please try again.'
}

function ProductForm({
  product,
  categories,
  canManage,
  onClose,
  onSave,
  onCreateCategory,
  saving,
}) {
  const [form, setForm] = useState({
    name: product?.name || '',
    sku: product?.sku || '',
    category_id: product?.category_id || '',
    description: product?.description || '',
    unit_of_measure: product?.unit_of_measure || 'piece',
    cost_price: product?.cost_price ?? '',
    selling_price: product?.selling_price ?? '',
    reorder_level: product?.reorder_level ?? '0',
  })

  const [error, setError] = useState('')

  function updateField(event) {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    if (!form.name.trim() || !form.sku.trim()) {
      setError('Product name and SKU are required.')
      return
    }

    if (
      form.cost_price === '' ||
      form.selling_price === '' ||
      !Number.isFinite(Number(form.cost_price)) ||
      !Number.isFinite(Number(form.selling_price)) ||
      Number(form.cost_price) < 0 ||
      Number(form.selling_price) < 0
    ) {
      setError('Enter valid cost and selling prices.')
      return
    }

    if (
      form.reorder_level === '' ||
      !Number.isFinite(Number(form.reorder_level)) ||
      Number(form.reorder_level) < 0
    ) {
      setError('Enter a valid reorder level.')
      return
    }

    const payload = {
      name: form.name.trim(),
      sku: form.sku.trim(),
      category_id: form.category_id || null,
      description: form.description.trim() || null,
      unit_of_measure: form.unit_of_measure.trim(),
      cost_price: Number(form.cost_price),
      selling_price: Number(form.selling_price),
      reorder_level: Number(form.reorder_level),
    }

    try {
      await onSave(payload)
    } catch (saveError) {
      setError(getErrorMessage(saveError))
    }
  }

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center overflow-y-auto bg-slate-950/50 p-4">
      <div className="my-auto w-full max-w-2xl rounded-2xl bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
          <div>
            <h3 className="text-lg font-bold text-slate-900">
              {product ? 'Edit product' : 'Add product'}
            </h3>
            <p className="mt-1 text-sm text-slate-500">
              Enter the product details below.
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
            aria-label="Close form"
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5 p-6">
          {error && (
            <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle size={18} className="mt-0.5 shrink-0" />
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Product name *
              </span>
              <input
                name="name"
                value={form.name}
                onChange={updateField}
                required
                maxLength={150}
                placeholder="e.g. Samsung Galaxy A55"
                className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                SKU *
              </span>
              <input
                name="sku"
                value={form.sku}
                onChange={updateField}
                required
                maxLength={80}
                placeholder="e.g. SAM-A55-001"
                className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block sm:col-span-2">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Category
              </span>
              <div className="flex gap-2">
                <select
                  name="category_id"
                  value={form.category_id}
                  onChange={updateField}
                  className="min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">No category</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
                </select>

                {canManage && (
                  <button
                    type="button"
                    onClick={onCreateCategory}
                    className="shrink-0 rounded-lg border border-blue-200 px-3 py-2 text-sm font-medium text-blue-700 hover:bg-blue-50"
                  >
                    <Plus size={16} className="inline" />
                    <span className="ml-1">Category</span>
                  </button>
                )}
              </div>
            </label>

            <label className="block sm:col-span-2">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Description
              </span>
              <textarea
                name="description"
                value={form.description}
                onChange={updateField}
                rows={2}
                placeholder="Optional product description"
                className="w-full resize-y rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Unit of measure *
              </span>
              <input
                name="unit_of_measure"
                value={form.unit_of_measure}
                onChange={updateField}
                required
                maxLength={30}
                placeholder="piece"
                className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Reorder level *
              </span>
              <input
                name="reorder_level"
                type="number"
                min="0"
                step="0.001"
                value={form.reorder_level}
                onChange={updateField}
                required
                className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Cost price (KES) *
              </span>
              <input
                name="cost_price"
                type="number"
                min="0"
                step="0.01"
                value={form.cost_price}
                onChange={updateField}
                required
                className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">
                Selling price (KES) *
              </span>
              <input
                name="selling_price"
                type="number"
                min="0"
                step="0.01"
                value={form.selling_price}
                onChange={updateField}
                required
                className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </label>
          </div>

          <div className="flex justify-end gap-3 border-t border-slate-100 pt-5">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {saving && <LoaderCircle size={16} className="animate-spin" />}
              {product ? 'Save changes' : 'Create product'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function CategoryForm({ onClose, onSave, saving }) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    if (!name.trim()) {
      setError('Category name is required.')
      return
    }

    try {
      await onSave({
        name: name.trim(),
        description: description.trim() || null,
      })
    } catch (saveError) {
      setError(getErrorMessage(saveError))
    }
  }

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-slate-950/50 p-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl"
      >
        <div className="mb-5 flex items-center justify-between">
          <h3 className="text-lg font-bold text-slate-900">
            Create category
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
            aria-label="Close category form"
          >
            <X size={19} />
          </button>
        </div>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}

        <label className="mb-4 block">
          <span className="mb-1.5 block text-sm font-medium text-slate-700">
            Category name *
          </span>
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={100}
            required
            placeholder="e.g. Smartphones"
            className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
          />
        </label>

        <label className="mb-5 block">
          <span className="mb-1.5 block text-sm font-medium text-slate-700">
            Description
          </span>
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            maxLength={255}
            rows={2}
            placeholder="Optional description"
            className="w-full resize-y rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
          />
        </label>

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {saving && <LoaderCircle size={16} className="animate-spin" />}
            Create category
          </button>
        </div>
      </form>
    </div>
  )
}

function Products({ business }) {
  const { accessToken } = useAuth()

  const canManage = ['Owner', 'Manager'].includes(business?.role)

  const [products, setProducts] = useState([])
  const [categories, setCategories] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [showInactive, setShowInactive] = useState(false)
  const [productFormOpen, setProductFormOpen] = useState(false)
  const [categoryFormOpen, setCategoryFormOpen] = useState(false)
  const [selectedProduct, setSelectedProduct] = useState(null)

  const loadProducts = useCallback(async () => {
    if (!business?.id || !accessToken) {
      setLoading(false)
      return
    }

    try {
      const [productResult, categoryResult] = await Promise.all([
        apiRequest(
          `/products?include_inactive=${showInactive}`,
          { token: accessToken, businessId: business.id }
        ),
        apiRequest('/categories', {
          token: accessToken,
          businessId: business.id,
        }),
      ])

      setProducts(productResult || [])
      setCategories(categoryResult || [])
      setError('')
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }, [business, accessToken, showInactive])

 useEffect(() => {
    let cancelled = false

    async function fetchInitialData() {
      if (!business?.id || !accessToken) return

      try {
        const [productResult, categoryResult] = await Promise.all([
          apiRequest(
            `/products?include_inactive=${showInactive}`,
            { token: accessToken, businessId: business.id }
          ),
          apiRequest('/categories', {
            token: accessToken,
            businessId: business.id,
          }),
        ])

        if (!cancelled) {
          setProducts(productResult || [])
          setCategories(categoryResult || [])
          setError('')
        }
      } catch (requestError) {
        if (!cancelled) {
          setError(getErrorMessage(requestError))
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    fetchInitialData()

    return () => {
      cancelled = true
    }
  }, [business?.id, accessToken, showInactive])

const filteredProducts = useMemo(() => {
    const query = search.trim().toLowerCase()

    if (!query) {
      return products
    }

    return products.filter((product) => {
      const category = categories.find(
        (item) => item.id === product.category_id
      )?.name || ''

      return [
        product.name,
        product.sku,
        category,
      ].some((value) =>
        String(value || '').toLowerCase().includes(query)
      )
    })
  }, [products, categories, search])

  async function handleSaveProduct(payload) {
    setSaving(true)
    setError('')
    setNotice('')

    try {
      if (selectedProduct) {
        await apiRequest(`/products/${selectedProduct.id}`, {
          method: 'PATCH',
          body: payload,
          token: accessToken,
          businessId: business.id,
        })
        setNotice('Product updated successfully.')
      } else {
        await apiRequest('/products', {
          method: 'POST',
          body: payload,
          token: accessToken,
          businessId: business.id,
        })
        setNotice('Product created successfully.')
      }

      setProductFormOpen(false)
      setSelectedProduct(null)
      await loadProducts()
    } finally {
      setSaving(false)
    }
  }

  async function handleCreateCategory(payload) {
    setSaving(true)
    setError('')
    setNotice('')

    try {
      const category = await apiRequest('/categories', {
        method: 'POST',
        body: payload,
        token: accessToken,
        businessId: business.id,
      })

      setCategories((current) => [...current, category])
      setCategoryFormOpen(false)
      setNotice('Category created successfully.')
    } finally {
      setSaving(false)
    }
  }

  async function handleDeactivate(product) {
    const confirmed = window.confirm(
      `Deactivate "${product.name}"? It will no longer appear in the active product list.`
    )

    if (!confirmed) return

    setError('')
    setNotice('')

    try {
      await apiRequest(`/products/${product.id}`, {
        method: 'DELETE',
        token: accessToken,
        businessId: business.id,
      })

      setNotice('Product deactivated successfully.')
      await loadProducts()
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    }
  }

  function openCreateForm() {
    setSelectedProduct(null)
    setProductFormOpen(true)
  }

  function openEditForm(product) {
    setSelectedProduct(product)
    setProductFormOpen(true)
  }

  function handleInactiveChange(event) {
    setLoading(true)
    setShowInactive(event.target.checked)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold text-slate-900">
            Product catalogue
          </h3>
          <p className="mt-1 text-sm text-slate-500">
            Manage the products sold by your business.
          </p>
        </div>

        {canManage && (
          <button
            type="button"
            onClick={openCreateForm}
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          >
            <Plus size={18} />
            Add product
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
              <Package size={20} />
            </div>
            <div>
              <p className="text-xs text-slate-500">Products displayed</p>
              <p className="text-xl font-bold text-slate-900">
                {products.length}
              </p>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
              <Check size={20} />
            </div>
            <div>
              <p className="text-xs text-slate-500">Active products</p>
              <p className="text-xl font-bold text-slate-900">
                {products.filter((product) => product.is_active).length}
              </p>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-50 text-violet-600">
              <Tag size={20} />
            </div>
            <div>
              <p className="text-xs text-slate-500">Categories</p>
              <p className="text-xl font-bold text-slate-900">
                {categories.length}
              </p>
            </div>
          </div>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertCircle size={18} className="mt-0.5 shrink-0" />
          <span>{error}</span>
          <button
            type="button"
            onClick={() => {
              setLoading(true)
              loadProducts()
            }}
            className="ml-auto shrink-0 font-semibold underline"
          >
            Retry
          </button>
        </div>
      )}

      {notice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">
          <Check size={17} />
          {notice}
          <button
            type="button"
            onClick={() => setNotice('')}
            className="ml-auto rounded p-1 hover:bg-emerald-100"
            aria-label="Dismiss message"
          >
            <X size={16} />
          </button>
        </div>
      )}

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
          <div className="relative min-w-0 flex-1 sm:max-w-sm">
            <Search
              size={18}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, SKU or category..."
              className="w-full rounded-lg border border-slate-200 py-2.5 pl-10 pr-3 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-600">
            <input
              type="checkbox"
              checked={showInactive}
              onChange={handleInactiveChange}
              className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            Show inactive products
          </label>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-3 py-16 text-sm text-slate-500">
            <LoaderCircle size={20} className="animate-spin text-blue-600" />
            Loading products...
          </div>
        ) : filteredProducts.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
              <Package size={26} />
            </div>
            <h4 className="mt-4 font-semibold text-slate-800">
              {search ? 'No matching products' : 'No products yet'}
            </h4>
            <p className="mt-1 text-sm text-slate-500">
              {search
                ? 'Try another product name, SKU or category.'
                : 'Add your first product to start building your catalogue.'}
            </p>
            {!search && canManage && (
              <button
                type="button"
                onClick={openCreateForm}
                className="mt-4 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
              >
                <Plus size={17} />
                Add your first product
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-4 font-semibold">Product</th>
                  <th className="px-5 py-4 font-semibold">Category</th>
                  <th className="px-5 py-4 font-semibold">Cost price</th>
                  <th className="px-5 py-4 font-semibold">Selling price</th>
                  <th className="px-5 py-4 font-semibold">Reorder level</th>
                  <th className="px-5 py-4 font-semibold">Status</th>
                  {canManage && (
                    <th className="px-5 py-4 text-right font-semibold">
                      Actions
                    </th>
                  )}
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {filteredProducts.map((product) => {
                  const category = categories.find(
                    (item) => item.id === product.category_id
                  )

                  return (
                    <tr key={product.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-4">
                        <p className="font-semibold text-slate-800">
                          {product.name}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          SKU: {product.sku}
                        </p>
                      </td>

                      <td className="px-5 py-4 text-slate-600">
                        {category?.name || 'Uncategorised'}
                      </td>

                      <td className="px-5 py-4 font-medium text-slate-700">
                        {formatKES(product.cost_price)}
                      </td>

                      <td className="px-5 py-4 font-medium text-slate-700">
                        {formatKES(product.selling_price)}
                      </td>

                      <td className="px-5 py-4 text-slate-600">
                        {Number(product.reorder_level || 0).toLocaleString('en-KE')} {product.unit_of_measure}
                      </td>

                      <td className="px-5 py-4">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${
                            product.is_active
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {product.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>

                      {canManage && (
                        <td className="px-5 py-4">
                          <div className="flex justify-end gap-2">
                            <button
                              type="button"
                              onClick={() => openEditForm(product)}
                              title="Edit product"
                              className="rounded-lg p-2 text-slate-500 hover:bg-blue-50 hover:text-blue-700"
                            >
                              <Edit2 size={17} />
                            </button>

                            {product.is_active && (
                              <button
                                type="button"
                                onClick={() => handleDeactivate(product)}
                                title="Deactivate product"
                                className="rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600"
                              >
                                <X size={18} />
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        {!loading && filteredProducts.length > 0 && (
          <div className="border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
            Showing {filteredProducts.length} of {products.length} products
          </div>
        )}
      </section>

      {productFormOpen && (
        <ProductForm
          product={selectedProduct}
          categories={categories}
          canManage={canManage}
          onClose={() => {
            setProductFormOpen(false)
            setSelectedProduct(null)
          }}
          onSave={handleSaveProduct}
          onCreateCategory={() => setCategoryFormOpen(true)}
          saving={saving}
        />
      )}

      {categoryFormOpen && (
        <CategoryForm
          onClose={() => setCategoryFormOpen(false)}
          onSave={handleCreateCategory}
          saving={saving}
        />
      )}
    </div>
  )
}

export default Products
