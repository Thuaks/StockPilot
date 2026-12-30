import { useEffect, useState } from 'react'
import { Bell, Check, CheckCheck, LoaderCircle } from 'lucide-react'
import { apiRequest } from '../lib/api'

function formatNotificationTime(value) {
  if (!value) return 'Unknown time'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return 'Unknown time'

  const minutes = Math.max(
    0,
    Math.floor((Date.now() - date.getTime()) / 60000)
  )

  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes}m ago`

  const hours = Math.floor(minutes / 60)

  if (hours < 24) return `${hours}h ago`

  const days = Math.floor(hours / 24)

  if (days < 7) return `${days}d ago`

  return date.toLocaleDateString('en-KE', {
    day: 'numeric',
    month: 'short',
  })
}

function NotificationBell({ businessId, accessToken }) {
  const [isOpen, setIsOpen] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const [updatingId, setUpdatingId] = useState(null)
  const [markingAll, setMarkingAll] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!businessId || !accessToken) {
    return undefined
    }

    let active = true

    async function loadUnreadCount() {
      try {
        const result = await apiRequest('/notifications/unread-count', {
          token: accessToken,
          businessId,
        })

        if (active) {
          setUnreadCount(result.unread_count || 0)
        }
      } catch {
        // Keep the last known count if a background refresh fails.
      }
    }

    loadUnreadCount()

    const intervalId = window.setInterval(loadUnreadCount, 60000)

    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [businessId, accessToken])

  async function loadNotifications() {
    setLoading(true)
    setError('')

    try {
      const result = await apiRequest(
        '/notifications?status=ACTIVE&page=1&page_size=10',
        {
          token: accessToken,
          businessId,
        }
      )

      setNotifications(result.items || [])
    } catch (requestError) {
      setError(
        requestError.message || 'Unable to load notifications.'
      )
    } finally {
      setLoading(false)
    }
  }

  async function toggleNotifications() {
    const nextOpen = !isOpen
    setIsOpen(nextOpen)

    if (nextOpen) {
      await loadNotifications()
    }
  }

  async function markAsRead(notification) {
    if (notification.is_read) return

    setUpdatingId(notification.id)
    setError('')

    try {
      await apiRequest(`/notifications/${notification.id}/read`, {
        method: 'PATCH',
        token: accessToken,
        businessId,
      })

      setNotifications((current) =>
        current.map((item) =>
          item.id === notification.id
            ? { ...item, is_read: true }
            : item
        )
      )

      setUnreadCount((current) => Math.max(0, current - 1))
    } catch (requestError) {
      setError(
        requestError.message || 'Unable to update notification.'
      )
    } finally {
      setUpdatingId(null)
    }
  }

  async function markAllAsRead() {
    if (unreadCount === 0) return

    setMarkingAll(true)
    setError('')

    try {
      await apiRequest('/notifications/read-all', {
        method: 'PATCH',
        token: accessToken,
        businessId,
      })

      setNotifications((current) =>
        current.map((item) => ({ ...item, is_read: true }))
      )

      setUnreadCount(0)
    } catch (requestError) {
      setError(
        requestError.message || 'Unable to mark notifications as read.'
      )
    } finally {
      setMarkingAll(false)
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        aria-label={`Notifications${unreadCount > 0 ? `, ${unreadCount} unread` : ''}`}
        aria-expanded={isOpen}
        onClick={toggleNotifications}
        className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
      >
        <Bell size={20} strokeWidth={1.8} />

        {unreadCount > 0 && (
          <span className="absolute -right-0.5 -top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-semibold text-white">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {isOpen && (
        <>
          <button
            type="button"
            aria-label="Close notifications"
            onClick={() => setIsOpen(false)}
            className="fixed inset-0 z-40 cursor-default"
          />

          <section
            aria-label="Notifications panel"
            className="absolute right-0 z-50 mt-3 w-[min(360px,calc(100vw-2rem))] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">
                  Notifications
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  {unreadCount} unread
                </p>
              </div>

              <button
                type="button"
                onClick={markAllAsRead}
                disabled={unreadCount === 0 || markingAll}
                className="flex items-center gap-1.5 text-xs font-medium text-blue-600 hover:text-blue-700 disabled:cursor-not-allowed disabled:text-slate-400"
              >
                {markingAll ? (
                  <LoaderCircle size={14} className="animate-spin" />
                ) : (
                  <CheckCheck size={14} />
                )}
                Mark all read
              </button>
            </div>

            {error && (
              <p className="border-b border-red-100 bg-red-50 px-4 py-2 text-xs text-red-700">
                {error}
              </p>
            )}

            <div className="max-h-[420px] overflow-y-auto">
              {loading ? (
                <div className="flex items-center justify-center gap-2 p-8 text-sm text-slate-500">
                  <LoaderCircle size={17} className="animate-spin" />
                  Loading notifications...
                </div>
              ) : notifications.length === 0 ? (
                <div className="px-4 py-10 text-center">
                  <Bell className="mx-auto mb-2 text-slate-300" size={25} />
                  <p className="text-sm font-medium text-slate-700">
                    You're all caught up
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    No active stock alerts at the moment.
                  </p>
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {notifications.map((notification) => (
                    <div
                      key={notification.id}
                      className={`px-4 py-3 ${
                        notification.is_read ? 'bg-white' : 'bg-blue-50/60'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <div
                          className={`mt-0.5 h-2.5 w-2.5 shrink-0 rounded-full ${
                            notification.type === 'OUT_OF_STOCK'
                              ? 'bg-red-500'
                              : 'bg-amber-500'
                          }`}
                        />

                        <div className="min-w-0 flex-1">
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-sm font-semibold text-slate-800">
                              {notification.title}
                            </p>

                            {!notification.is_read && (
                              <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-blue-600" />
                            )}
                          </div>

                          <p className="mt-1 text-xs leading-5 text-slate-600">
                            {notification.message}
                          </p>

                          <div className="mt-2 flex items-center justify-between gap-2">
                            <span className="text-[11px] text-slate-400">
                              {formatNotificationTime(notification.created_at)}
                            </span>

                            {!notification.is_read && (
                              <button
                                type="button"
                                disabled={updatingId === notification.id}
                                onClick={() => markAsRead(notification)}
                                className="flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 disabled:opacity-50"
                              >
                                {updatingId === notification.id ? (
                                  <LoaderCircle
                                    size={13}
                                    className="animate-spin"
                                  />
                                ) : (
                                  <Check size={13} />
                                )}
                                Mark read
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  )
}

export default NotificationBell
