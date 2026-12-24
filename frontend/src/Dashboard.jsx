
import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Boxes,
  ChartNoAxesCombined,
  ChevronDown,
  CircleDollarSign,
  LayoutDashboard,
  Menu,
  Package,
  PackageCheck,
  Search,
  Settings,
  ShoppingCart,
  Truck,
  Users,
  Wallet,
  X,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import Products from './pages/Products.jsx'
import { useAuth } from './context/useAuth.js'
import { apiRequest } from './lib/api'

const navigation = [
  { name: 'Dashboard', icon: LayoutDashboard },
  { name: 'Products', icon: Package },
  { name: 'Inventory', icon: Boxes },
  { name: 'Sales', icon: ShoppingCart },
  { name: 'Purchases', icon: Truck },
  { name: 'Customers', icon: Users },
  { name: 'Suppliers', icon: PackageCheck },
  { name: 'Expenses', icon: Wallet },
  { name: 'Reports', icon: ChartNoAxesCombined },
]

const PAGE_SIZE = 100

function formatKES(value) {
  return `KES ${Number(value || 0).toLocaleString('en-KE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

function formatAxisValue(value) {
  return `${value / 1000}k`
}

function getDateKey(value) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return null
  }

  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

// Calculate chart dates once outside the React component.
const SALES_CHART_DATES = (() => {
  const today = new Date()

  return Array.from({ length: 30 }, (_, index) => {
    const date = new Date(today)
    date.setDate(today.getDate() - (29 - index))

    return {
      key: getDateKey(date),
      date: date.toLocaleDateString('en-KE', {
        day: 'numeric',
        month: 'short',
      }),
    }
  })
})()

function formatDate(value) {
  if (!value) return 'Unknown date'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Unknown date'
  }

  return date.toLocaleDateString('en-KE', {
    day: 'numeric',
    month: 'short',
  })
}

function timeAgo(value) {
  if (!value) return 'Unknown time'

  const date = new Date(value)
  const difference = Date.now() - date.getTime()

  if (Number.isNaN(difference)) return 'Unknown time'

  const minutes = Math.max(0, Math.floor(difference / 60000))

  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`

  const hours = Math.floor(minutes / 60)

  if (hours < 24) return `${hours} hour${hours === 1 ? '' : 's'} ago`

  const days = Math.floor(hours / 24)

  if (days < 7) return `${days} day${days === 1 ? '' : 's'} ago`

  return formatDate(value)
}

async function fetchAllPages(endpoint, token, businessId) {
  const firstPage = await apiRequest(
    `${endpoint}?page=1&page_size=${PAGE_SIZE}`,
    { token, businessId }
  )

  const items = [...(firstPage.items || [])]
  const totalPages = firstPage.pages || 1

  for (let page = 2; page <= totalPages; page += 1) {
    const result = await apiRequest(
      `${endpoint}?page=${page}&page_size=${PAGE_SIZE}`,
      { token, businessId }
    )

    items.push(...(result.items || []))
  }

  return items
}

function SalesTooltip({ active, payload, label }) {
  if (!active || !payload?.length) {
    return null
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-lg">
      <p className="mb-1 text-xs font-medium text-slate-500">{label}</p>
      <p className="text-sm font-bold text-slate-900">
        {formatKES(payload[0].value)}
      </p>
      <p className="mt-1 text-xs text-blue-600">Completed sales</p>
    </div>
  )
}

function MetricCard({ metric }) {
  const colors = {
    blue: 'bg-blue-50 text-blue-600',
    emerald: 'bg-emerald-50 text-emerald-600',
    violet: 'bg-violet-50 text-violet-600',
    amber: 'bg-amber-50 text-amber-600',
    cyan: 'bg-cyan-50 text-cyan-600',
  }

  const Icon = metric.icon
  const isWarning = metric.color === 'amber'

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-slate-500">{metric.title}</p>

        <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${colors[metric.color]}`}>
          <Icon size={20} strokeWidth={1.8} />
        </div>
      </div>

      <p className="mt-4 text-2xl font-bold tracking-tight text-slate-900">
        {metric.value}
      </p>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        <span className={`flex items-center gap-1 text-sm font-semibold ${isWarning ? 'text-amber-600' : 'text-emerald-600'}`}>
          {isWarning ? <AlertTriangle size={14} /> : <ArrowUpRight size={15} />}
          {metric.change}
        </span>

        <span className="text-xs text-slate-400">{metric.note}</span>
      </div>
    </div>
  )
}

function EmptyMessage({ children }) {
  return (
    <p className="py-8 text-center text-sm text-slate-400">
      {children}
    </p>
  )
}

function Dashboard({ business }) {
  const { user, accessToken, logout } = useAuth()

  const [activePage, setActivePage] = useState('Dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [dashboardData, setDashboardData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const hasDashboardContext = Boolean(business?.id && accessToken)

  // Never display data belonging to a different selected business.
  const currentDashboardData =
    hasDashboardContext && dashboardData?.businessId === business.id
      ? dashboardData
      : null

  const isLoading = hasDashboardContext && loading

  const fullName = user?.full_name || 'User'
  const firstName = fullName.trim().split(/\s+/)[0]
  const initials = fullName
    .trim()
    .split(/\s+/)
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  useEffect(() => {
    if (!business?.id || !accessToken) {
      return undefined
    }

    let active = true

    async function loadDashboard() {
      setLoading(true)
      setError('')

      try {
        const [
          sales,
          expenses,
          products,
          inventory,
          movements,
        ] = await Promise.all([
          fetchAllPages('/sales', accessToken, business.id),
          fetchAllPages('/expenses', accessToken, business.id),
          apiRequest('/products', {
            token: accessToken,
            businessId: business.id,
          }),
          apiRequest('/inventory', {
            token: accessToken,
            businessId: business.id,
          }),
          apiRequest('/inventory/movements?page=1&page_size=10', {
            token: accessToken,
            businessId: business.id,
          }),
        ])

        if (active) {
          setDashboardData({
            businessId: business.id,
            sales,
            expenses,
            products,
            inventory,
            movements: movements.items || [],
          })
        }
      } catch (requestError) {
        if (active) {
          setError(
            requestError.message || 'Unable to load dashboard data.'
          )
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadDashboard()

    return () => {
      active = false
    }
  }, [business?.id, accessToken])

  const completedSales = useMemo(
    () => (currentDashboardData?.sales || []).filter(
      (sale) => sale.status === 'Completed'
    ),
    [currentDashboardData]
  )

  const metrics = useMemo(() => {
    const sales = completedSales
    const expenses = currentDashboardData?.expenses || []
    const products = currentDashboardData?.products || []
    const inventory = currentDashboardData?.inventory || []

    const totalSales = sales.reduce(
      (sum, sale) => sum + Number(sale.total_amount || 0),
      0
    )

    const revenue = sales.reduce(
      (sum, sale) => sum + (sale.payments || [])
        .filter((payment) => payment.status === 'Completed')
        .reduce(
          (paymentSum, payment) => paymentSum + Number(payment.amount || 0),
          0
        ),
      0
    )

    const totalExpenses = expenses.reduce(
      (sum, expense) => sum + Number(expense.amount || 0),
      0
    )

    const activeProducts = products.filter(
      (product) => product.is_active
    )

    const productMap = new Map(
      activeProducts.map((product) => [product.id, product])
    )

    const lowStockCount = inventory.filter((item) => {
      const product = productMap.get(item.product_id)

      return product &&
        Number(item.quantity_on_hand || 0) <= Number(product.reorder_level || 0)
    }).length

    return [
      {
        title: 'Total Sales',
        value: formatKES(totalSales),
        change: `${sales.length} completed`,
        note: 'Completed sales',
        icon: ShoppingCart,
        color: 'blue',
      },
      {
        title: 'Revenue',
        value: formatKES(revenue),
        change: 'Payments received',
        note: 'Completed payments',
        icon: CircleDollarSign,
        color: 'emerald',
      },
      {
        title: 'Products',
        value: activeProducts.length.toLocaleString('en-KE'),
        change: `${products.length - activeProducts.length} inactive`,
        note: 'Active products',
        icon: Package,
        color: 'violet',
      },
      {
        title: 'Low Stock Alerts',
        value: lowStockCount.toLocaleString('en-KE'),
        change: lowStockCount > 0 ? 'Needs attention' : 'All looking good',
        note: 'At or below reorder level',
        icon: AlertTriangle,
        color: 'amber',
      },
      {
        title: 'Expenses',
        value: formatKES(totalExpenses),
        change: `${expenses.length} recorded`,
        note: 'All recorded expenses',
        icon: Wallet,
        color: 'cyan',
      },
    ]
  }, [completedSales, currentDashboardData])

  const salesData = useMemo(() => {
    const dailyTotals = new Map()

    for (const sale of completedSales) {
      const key = getDateKey(sale.sale_date)

      if (key) {
        dailyTotals.set(
          key,
          (dailyTotals.get(key) || 0) + Number(sale.total_amount || 0)
        )
      }
    }

    return SALES_CHART_DATES.map(({ key, date }) => ({
      date,
      amount: dailyTotals.get(key) || 0,
    }))
  }, [completedSales])

  const inventoryOverview = useMemo(() => {
    const products = (currentDashboardData?.products || []).filter(
      (product) => product.is_active
    )
    const inventory = currentDashboardData?.inventory || []
    const inventoryMap = new Map(
      inventory.map((item) => [item.product_id, item])
    )

    let inStock = 0
    let lowStock = 0
    let outOfStock = 0

    for (const product of products) {
      const item = inventoryMap.get(product.id)
      const quantity = Number(item?.quantity_on_hand || 0)
      const reorderLevel = Number(product.reorder_level || 0)

      if (quantity <= 0) {
        outOfStock += 1
      } else if (quantity <= reorderLevel) {
        lowStock += 1
      } else {
        inStock += 1
      }
    }

    const total = products.length

    const percentage = (count) => total
      ? (count / total) * 100
      : 0

    return {
      total,
      inStock,
      lowStock,
      outOfStock,
      inStockPercentage: percentage(inStock),
      lowStockPercentage: percentage(lowStock),
      outOfStockPercentage: percentage(outOfStock),
    }
  }, [currentDashboardData])

  const topProducts = useMemo(() => {
    const totals = new Map()

    for (const sale of completedSales) {
      for (const item of sale.items || []) {
        const key = item.product_id || item.product_name
        const current = totals.get(key) || {
          name: item.product_name || 'Unknown product',
          sales: 0,
        }

        current.sales += Number(item.line_total || 0)
        totals.set(key, current)
      }
    }

    const sorted = [...totals.values()]
      .sort((a, b) => b.sales - a.sales)
      .slice(0, 4)

    const maximum = sorted[0]?.sales || 0

    return sorted.map((product) => ({
      ...product,
      share: maximum > 0 ? (product.sales / maximum) * 100 : 0,
    }))
  }, [completedSales])

  const activities = useMemo(() => {
    const sales = (currentDashboardData?.sales || [])
      .filter((sale) => sale.status === 'Completed')
      .map((sale) => ({
        id: `sale-${sale.id}`,
        title: 'Sale completed',
        detail: `${sale.sale_number} · ${formatKES(sale.total_amount)}`,
        date: sale.sale_date,
        icon: ShoppingCart,
        color: 'bg-emerald-100 text-emerald-700',
      }))

    const expenses = (currentDashboardData?.expenses || []).map((expense) => ({
      id: `expense-${expense.id}`,
      title: 'Expense recorded',
      detail: `${expense.category} · ${formatKES(expense.amount)}`,
      date: expense.created_at || expense.expense_date,
      icon: Wallet,
      color: 'bg-amber-100 text-amber-700',
    }))

    const movements = (currentDashboardData?.movements || []).map((movement) => ({
      id: `movement-${movement.id}`,
      title: 'Stock movement',
      detail: `${movement.movement_type.replaceAll('_', ' ')} · Qty: ${movement.quantity}`,
      date: movement.created_at,
      icon: Package,
      color: 'bg-blue-100 text-blue-700',
    }))

    return [...sales, ...expenses, ...movements]
      .sort((a, b) => new Date(b.date) - new Date(a.date))
      .slice(0, 5)
  }, [currentDashboardData])

  async function handleLogout() {
    try {
      await logout()
    } catch {
      // AuthContext clears the local session even if the API fails.
    }
  }

  const stockSegments = [
    {
      label: 'In Stock',
      value: inventoryOverview.inStock,
      percentage: inventoryOverview.inStockPercentage,
      color: 'bg-blue-600',
    },
    {
      label: 'Low Stock',
      value: inventoryOverview.lowStock,
      percentage: inventoryOverview.lowStockPercentage,
      color: 'bg-amber-500',
    },
    {
      label: 'Out of Stock',
      value: inventoryOverview.outOfStock,
      percentage: inventoryOverview.outOfStockPercentage,
      color: 'bg-slate-300',
    },
  ]

  return (
    <div className="min-h-screen bg-slate-100 text-slate-800">
      {sidebarOpen && (
        <button
          aria-label="Close sidebar"
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-40 bg-slate-950/40 lg:hidden"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-20 items-center gap-3 border-b border-slate-100 px-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-xl font-bold text-white">
            S
          </div>

          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              StockPilot
            </h1>
            <p className="text-xs text-slate-500">Business Management</p>
          </div>

          <button
            aria-label="Close sidebar"
            onClick={() => setSidebarOpen(false)}
            className="ml-auto rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
          >
            <X size={19} />
          </button>
        </div>

        <button
          type="button"
          onClick={handleLogout}
          className="mx-4 mt-3 w-auto rounded-lg px-3 py-2 text-left text-sm font-medium text-red-600 transition hover:bg-red-50"
        >
          Sign out
        </button>

        <nav className="flex-1 space-y-1 overflow-y-auto px-4 py-6">
          <p className="mb-4 px-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>

          {navigation.map((item) => {
            const isActive = activePage === item.name
            const Icon = item.icon

            return (
              <button
                key={item.name}
                onClick={() => {
                  setActivePage(item.name)
                  setSidebarOpen(false)
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <Icon size={19} strokeWidth={1.8} />
                {item.name}

                {isActive && (
                  <span className="ml-auto h-2 w-2 rounded-full bg-blue-600" />
                )}
              </button>
            )
          })}
        </nav>

        <div className="border-t border-slate-100 p-4">
          <button
            onClick={() => {
              setActivePage('Settings')
              setSidebarOpen(false)
            }}
            className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium ${
              activePage === 'Settings'
                ? 'bg-blue-50 text-blue-700'
                : 'text-slate-600 hover:bg-slate-50'
            }`}
          >
            <Settings size={19} strokeWidth={1.8} />
            Settings
          </button>

          <div className="mt-4 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 font-semibold text-blue-700">
              {initials}
            </div>

            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-slate-800">
                {fullName}
              </p>
              <p className="text-xs text-slate-500">{business.role}</p>
            </div>
          </div>
        </div>
      </aside>

      <div className="min-h-screen lg:pl-64">
        <header className="sticky top-0 z-30 flex h-20 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              <Menu size={21} />
            </button>

            <div>
              <p className="text-sm font-semibold text-slate-800">
                {business.name}
              </p>
              <p className="text-xs text-slate-500">Business workspace</p>
            </div>

            <ChevronDown size={16} className="text-slate-400" />
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 md:flex">
              <Search size={17} className="text-slate-400" />
              <input
                type="search"
                placeholder="Search products, sales..."
                className="w-48 bg-transparent text-sm outline-none placeholder:text-slate-400"
              />
            </div>

            <div className="hidden h-9 w-px bg-slate-200 sm:block" />

            <button
              aria-label="Notifications"
              className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
            >
              <Bell size={20} strokeWidth={1.8} />
            </button>

            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 text-sm font-semibold text-blue-700">
              {initials}
            </div>
          </div>
        </header>

        <main className="p-4 sm:p-6 lg:p-8">
          <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="mb-1 text-sm text-slate-500">
                Workspace / {activePage}
              </p>

              <h2 className="text-2xl font-bold tracking-tight text-slate-900">
                {activePage === 'Dashboard'
                  ? `Welcome back, ${firstName}!`
                  : activePage}
              </h2>

              <p className="mt-1 text-sm text-slate-500">
                {activePage === 'Dashboard'
                  ? "Here's what's happening with your business today."
                  : activePage === 'Products'
                    ? 'Manage your product catalogue, categories and pricing.'
                    : `${activePage} management will appear here.`}
              </p>
            </div>
          </div>

          {activePage === 'Dashboard' ? (
            <>
              {hasDashboardContext && error && (
                <div className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                  {error}
                  <button
                    onClick={() => window.location.reload()}
                    className="ml-2 font-semibold underline"
                  >
                    Try again
                  </button>
                </div>
              )}

              <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
                {isLoading
                  ? Array.from({ length: 5 }, (_, index) => (
                    <div
                      key={index}
                      className="h-36 animate-pulse rounded-2xl border border-slate-200 bg-white"
                    />
                  ))
                  : metrics.map((metric) => (
                    <MetricCard key={metric.title} metric={metric} />
                  ))}
              </section>

              <section className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-5">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-slate-900">
                        Sales Overview
                      </h3>
                      <p className="mt-1 text-xs text-slate-500">
                        Completed sales over the last 30 days
                      </p>
                    </div>

                    <span className="rounded-lg bg-blue-50 px-3 py-2 text-xs font-medium text-blue-700">
                      Last 30 days
                    </span>
                  </div>

                  <div className="mt-6 h-64 w-full">
                    {isLoading ? (
                      <div className="h-full animate-pulse rounded-xl bg-slate-50" />
                    ) : (
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart
                          data={salesData}
                          margin={{ top: 12, right: 12, left: 0, bottom: 0 }}
                        >
                          <defs>
                            <linearGradient id="salesGradient" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="#2563eb" stopOpacity={0.22} />
                              <stop offset="95%" stopColor="#2563eb" stopOpacity={0.01} />
                            </linearGradient>
                          </defs>

                          <CartesianGrid
                            stroke="#e2e8f0"
                            strokeDasharray="4 4"
                            vertical={false}
                          />

                          <XAxis
                            dataKey="date"
                            tick={{ fill: '#94a3b8', fontSize: 11 }}
                            tickLine={false}
                            axisLine={false}
                            tickMargin={12}
                            minTickGap={20}
                          />

                          <YAxis
                            tickFormatter={formatAxisValue}
                            tick={{ fill: '#94a3b8', fontSize: 11 }}
                            tickLine={false}
                            axisLine={false}
                            width={42}
                            domain={[0, 'auto']}
                          />

                          <Tooltip
                            content={<SalesTooltip />}
                            cursor={{
                              stroke: '#94a3b8',
                              strokeDasharray: '4 4',
                            }}
                          />

                          <Area
                            type="monotone"
                            dataKey="amount"
                            stroke="#2563eb"
                            strokeWidth={2.5}
                            fill="url(#salesGradient)"
                            activeDot={{
                              r: 5,
                              fill: '#2563eb',
                              stroke: '#ffffff',
                              strokeWidth: 2,
                            }}
                            dot={false}
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    )}
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-2">
                  <h3 className="font-semibold text-slate-900">
                    Inventory Overview
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Current product stock status
                  </p>

                  {isLoading ? (
                    <div className="mt-7 h-40 animate-pulse rounded-xl bg-slate-50" />
                  ) : (
                    <div className="mt-7 flex flex-col items-center gap-7 sm:flex-row sm:justify-around">
                      <div
                        className="flex h-40 w-40 shrink-0 items-center justify-center rounded-full"
                        style={{
                          background: `conic-gradient(#2563eb 0% ${inventoryOverview.inStockPercentage}%, #f59e0b ${inventoryOverview.inStockPercentage}% ${inventoryOverview.inStockPercentage + inventoryOverview.lowStockPercentage}%, #cbd5e1 ${inventoryOverview.inStockPercentage + inventoryOverview.lowStockPercentage}% 100%)`,
                        }}
                      >
                        <div className="flex h-24 w-24 flex-col items-center justify-center rounded-full bg-white">
                          <span className="text-2xl font-bold text-slate-900">
                            {inventoryOverview.total}
                          </span>
                          <span className="text-xs text-slate-500">
                            Products
                          </span>
                        </div>
                      </div>

                      <div className="w-full space-y-4">
                        {stockSegments.map((item) => (
                          <div
                            key={item.label}
                            className="flex items-center justify-between gap-3 text-sm"
                          >
                            <div className="flex items-center gap-2">
                              <span className={`h-3 w-3 rounded-full ${item.color}`} />
                              <span className="text-slate-600">
                                {item.label}
                              </span>
                            </div>
                            <span className="font-semibold text-slate-800">
                              {item.value} ({item.percentage.toFixed(0)}%)
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </section>

              <section className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="mb-5">
                    <h3 className="font-semibold text-slate-900">
                      Recent Activity
                    </h3>
                    <p className="mt-1 text-xs text-slate-500">
                      Latest sales, expenses and stock movements
                    </p>
                  </div>

                  {isLoading ? (
                    <div className="space-y-5">
                      {Array.from({ length: 4 }, (_, index) => (
                        <div
                          key={index}
                          className="h-12 animate-pulse rounded-lg bg-slate-50"
                        />
                      ))}
                    </div>
                  ) : activities.length === 0 ? (
                    <EmptyMessage>
                      No business activity has been recorded yet.
                    </EmptyMessage>
                  ) : (
                    <div className="space-y-5">
                      {activities.map((activity) => {
                        const Icon = activity.icon

                        return (
                          <div
                            key={activity.id}
                            className="flex items-center gap-3"
                          >
                            <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${activity.color}`}>
                              <Icon size={19} strokeWidth={1.8} />
                            </div>

                            <div className="min-w-0 flex-1">
                              <p className="text-sm font-medium text-slate-800">
                                {activity.title}
                              </p>
                              <p className="mt-1 truncate text-xs text-slate-500">
                                {activity.detail}
                              </p>
                            </div>

                            <span className="shrink-0 text-xs text-slate-400">
                              {timeAgo(activity.date)}
                            </span>
                          </div>
                        )
                      })}
                    </div>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="mb-5">
                    <h3 className="font-semibold text-slate-900">
                      Top Products
                    </h3>
                    <p className="mt-1 text-xs text-slate-500">
                      Best-performing products by completed sales value
                    </p>
                  </div>

                  {isLoading ? (
                    <div className="space-y-5">
                      {Array.from({ length: 4 }, (_, index) => (
                        <div
                          key={index}
                          className="h-12 animate-pulse rounded-lg bg-slate-50"
                        />
                      ))}
                    </div>
                  ) : topProducts.length === 0 ? (
                    <EmptyMessage>
                      No completed product sales to display yet.
                    </EmptyMessage>
                  ) : (
                    <div className="space-y-5">
                      {topProducts.map((product) => (
                        <div key={product.name}>
                          <div className="mb-2 flex items-center justify-between gap-3">
                            <span className="truncate text-sm font-medium text-slate-700">
                              {product.name}
                            </span>
                            <span className="shrink-0 text-sm font-semibold text-slate-800">
                              {formatKES(product.sales)}
                            </span>
                          </div>

                          <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                            <div
                              className="h-full rounded-full bg-blue-500"
                              style={{ width: `${product.share}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </section>
            </>
                    ) : activePage === 'Products' ? (
            <Products business={business} />
          ) : (
            <section className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
              <p className="text-sm text-slate-500">
                The {activePage.toLowerCase()} section is not built yet.
                We'll implement it as we develop the application.
              </p>
            </section>
          )}
        </main>
      </div>
    </div>
  )
}

export default Dashboard
