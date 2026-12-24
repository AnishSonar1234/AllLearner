import * as React from "react";
import {
  AlertTriangle,
  Bell,
  Briefcase,
  CalendarClock,
  CheckCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  deleteNotificationItem,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/lib/career-api";
import { cn } from "@/lib/utils";
import type { NotificationItem, NotificationType } from "@/types";

const TYPE_ICON: Record<NotificationType, React.ComponentType<{ className?: string }>> = {
  upcoming_task: CalendarClock,
  missed_deadline: AlertTriangle,
  learning_milestone: Sparkles,
  application_update: Briefcase,
  system: Bell,
};

const TYPE_COLOR: Record<NotificationType, string> = {
  upcoming_task: "text-primary",
  missed_deadline: "text-amber-500",
  learning_milestone: "text-emerald-500",
  application_update: "text-indigo-500",
  system: "text-muted-foreground",
};

function formatRelative(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const minutes = Math.floor(diffMs / 60000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export function NotificationBell() {
  const navigate = useNavigate();
  const [open, setOpen] = React.useState(false);
  const [items, setItems] = React.useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = React.useState(0);
  const [loading, setLoading] = React.useState(false);

  const load = React.useCallback(async (sync = true) => {
    setLoading(true);
    try {
      const response = await fetchNotifications({ limit: 20, sync });
      setItems(response.items);
      setUnreadCount(response.unread_count);
    } catch {
      // Non-blocking in header
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load(true);
  }, [load]);

  const handleOpenChange = (next: boolean) => {
    setOpen(next);
    if (next) {
      void load(true);
    }
  };

  const handleClickItem = async (item: NotificationItem) => {
    if (!item.is_read) {
      try {
        await markNotificationRead(item.id, true);
        setItems((prev) =>
          prev.map((row) => (row.id === item.id ? { ...row, is_read: true } : row)),
        );
        setUnreadCount((count) => Math.max(0, count - 1));
      } catch {
        // ignore
      }
    }
    if (item.action_url) {
      setOpen(false);
      navigate(item.action_url);
    }
  };

  const handleMarkAll = async () => {
    try {
      await markAllNotificationsRead();
      setItems((prev) => prev.map((row) => ({ ...row, is_read: true })));
      setUnreadCount(0);
      toast.success("All notifications marked as read");
    } catch {
      toast.error("Could not update notifications");
    }
  };

  const handleDelete = async (e: React.MouseEvent, item: NotificationItem) => {
    e.stopPropagation();
    try {
      await deleteNotificationItem(item.id);
      setItems((prev) => prev.filter((row) => row.id !== item.id));
      if (!item.is_read) setUnreadCount((count) => Math.max(0, count - 1));
    } catch {
      toast.error("Could not delete notification");
    }
  };

  return (
    <DropdownMenu open={open} onOpenChange={handleOpenChange}>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="relative"
          aria-label={unreadCount > 0 ? `Notifications (${unreadCount} unread)` : "Notifications"}
          title="Notifications"
        >
          <Bell className="h-4 w-4" />
          {unreadCount > 0 && (
            <span className="absolute right-1 top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-primary px-1 text-[10px] font-semibold text-primary-foreground">
              {unreadCount > 9 ? "9+" : unreadCount}
            </span>
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 p-0 sm:w-96">
        <div className="flex items-center justify-between border-b px-3.5 py-2.5">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold">Notifications</span>
            {unreadCount > 0 && <Badge variant="secondary">{unreadCount} new</Badge>}
          </div>
          {unreadCount > 0 && (
            <Button
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-xs"
              onClick={() => void handleMarkAll()}
            >
              <CheckCheck className="h-3.5 w-3.5" /> Mark all
            </Button>
          )}
        </div>

        <div className="max-h-96 overflow-y-auto">
          {loading && items.length === 0 ? (
            <p className="px-4 py-8 text-center text-xs text-muted-foreground">
              Loading notifications...
            </p>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center gap-1.5 px-4 py-8 text-center">
              <Bell className="h-6 w-6 text-muted-foreground/40" />
              <p className="text-sm font-medium">All caught up</p>
              <p className="text-xs text-muted-foreground">
                Task reminders, milestones, and application updates appear here.
              </p>
            </div>
          ) : (
            <ul className="divide-y">
              {items.map((item) => {
                const Icon = TYPE_ICON[item.notification_type] ?? Bell;
                return (
                  <li key={item.id}>
                    <div
                      role="button"
                      tabIndex={0}
                      onClick={() => void handleClickItem(item)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          void handleClickItem(item);
                        }
                      }}
                      className={cn(
                        "flex w-full cursor-pointer items-start gap-3 px-3.5 py-3 text-left transition-colors hover:bg-accent/60",
                        !item.is_read && "bg-primary/5",
                      )}
                    >
                      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", TYPE_COLOR[item.notification_type])} />
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <div className="flex items-center justify-between gap-2">
                          <p
                            className={cn(
                              "truncate text-xs",
                              item.is_read ? "font-medium" : "font-semibold",
                            )}
                          >
                            {item.title}
                          </p>
                          <span className="shrink-0 text-[10px] text-muted-foreground">
                            {formatRelative(item.created_at)}
                          </span>
                        </div>
                        {item.message && (
                          <p className="line-clamp-2 text-[11px] leading-snug text-muted-foreground">
                            {item.message}
                          </p>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={(e) => void handleDelete(e, item)}
                        className="shrink-0 rounded p-1 text-muted-foreground/60 hover:bg-muted hover:text-destructive"
                        aria-label="Delete notification"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
