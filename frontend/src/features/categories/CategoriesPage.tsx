import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errorDetail, type Category } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { CategoryFormModal } from "./CategoryFormModal";
import { Button } from "../../components/ui/Button";
import { SkeletonCards } from "../../components/ui/Skeleton";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { useToast } from "../../components/ui/Toast";
import { FolderOpen, Search } from "lucide-react";

/**
 * `isAdmin` is convenience only — the server enforces every permission
 * (FR-012); unauthorized calls are rejected regardless of what is rendered.
 */
export default function CategoriesPage({
  isAdmin: isAdminProp,
}: {
  isAdmin?: boolean;
} = {}) {
  const { user } = useAuth();
  const isAdmin = isAdminProp ?? (user?.role === "super_admin");
  const queryClient = useQueryClient();
  const { show } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingCategory, setEditingCategory] = useState<Category | null>(null);
  const [showInactive, setShowInactive] = useState(false);

  const q = searchParams.get("q") ?? "";
  const pageParam = Number(searchParams.get("page") ?? 1);
  const page = !isNaN(pageParam) && pageParam >= 1 ? pageParam : 1;

  function updateSearch(newQ: string) {
    const next = new URLSearchParams(searchParams);
    if (newQ.trim()) {
      next.set("q", newQ.trim());
    } else {
      next.delete("q");
    }
    next.set("page", "1");
    setSearchParams(next, { replace: true });
  }

  function setPage(newPage: number) {
    const next = new URLSearchParams(searchParams);
    if (newPage > 1) {
      next.set("page", String(newPage));
    } else {
      next.delete("page");
    }
    setSearchParams(next, { replace: true });
  }

  const categories = useQuery({
    queryKey: ["categories", { includeInactive: showInactive }],
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/categories", {
        params: { query: showInactive ? { include_inactive: true } : {} },
      });
      if (error) throw new Error(await errorDetail(response, error));
      return data ?? [];
    },
  });

  const setActive = useMutation({
    mutationFn: async (category: Category) => {
      const { error, response } = category.is_active
        ? await api.POST("/api/categories/{category_id}/deactivate", {
            params: { path: { category_id: category.id } },
          })
        : await api.POST("/api/categories/{category_id}/reactivate", {
            params: { path: { category_id: category.id } },
          });
      if (error) throw new Error(await errorDetail(response, error));
      return category;
    },
    onSuccess: (cat) => {
      setError(null);
      show({
        kind: "success",
        message: `Category "${cat.name}" ${cat.is_active ? "deactivated" : "reactivated"}`,
      });
      void queryClient.invalidateQueries({ queryKey: ["categories"] });
    },
    onError: (e: Error) => {
      setError(e.message);
      show({ kind: "error", message: e.message });
    },
  });

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Categories</h1>
          <p className="text-sm text-gray-500">
            {isAdmin
              ? "Manage ticket categories and approval workflows"
              : "Available ticket categories"}
          </p>
        </div>
        {isAdmin && (
          <Button
            variant="primary"
            onClick={() => setIsCreateOpen(true)}
          >
            New Category
          </Button>
        )}
      </div>

      {isAdmin && (
        <label className="flex items-center gap-2 text-sm text-gray-700">
          <input
            type="checkbox"
            aria-label="Show inactive"
            checked={showInactive}
            onChange={(e) => setShowInactive(e.target.checked)}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Show inactive
        </label>
      )}

      {error && (
        <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
          {error}
        </p>
      )}

      {categories.isLoading && <SkeletonCards count={3} />}

      {!categories.isLoading && (
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
          <input
            aria-label="Search categories"
            placeholder="Search categories by name…"
            value={q}
            onChange={(e) => updateSearch(e.target.value)}
            className="w-full rounded-md border border-gray-300 pl-9 pr-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          />
        </div>
      )}

      {!categories.isLoading && (categories.data?.length ?? 0) === 0 && (
        <EmptyState
          icon={FolderOpen}
          title="No categories found"
          message="Create your first ticket category to define workflows."
          action={
            isAdmin
              ? { label: "New Category", onClick: () => setIsCreateOpen(true) }
              : undefined
          }
        />
      )}

      {(() => {
        const all = categories.data ?? [];
        const filtered = all.filter((c) =>
          !q ? true : c.name.toLowerCase().includes(q.toLowerCase())
        );
        const pageSize = 20;
        const total = filtered.length;
        const paginated = filtered.slice((page - 1) * pageSize, page * pageSize);

        if (!categories.isLoading && all.length > 0 && total === 0) {
          return (
            <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-500">
              No categories matched "{q}".
            </div>
          );
        }

        if (all.length === 0) return null;

        return (
          <div>
            <ul className="space-y-3" aria-label="Category list">
              {paginated.map((category) => (
                <li
                  key={category.id}
                  className="flex items-center justify-between rounded-lg border border-gray-200 bg-white p-5 shadow-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-gray-900">{category.name}</span>
                      {category.needs_approval && (
                        <span className="inline-flex items-center rounded-full bg-violet-100 px-2.5 py-0.5 text-xs font-medium text-violet-800">
                          needs approval
                        </span>
                      )}
                      {!category.is_active && (
                        <span className="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-600">
                          inactive
                        </span>
                      )}
                    </div>
                    {category.description && (
                      <p className="mt-1 text-sm text-gray-500">{category.description}</p>
                    )}
                  </div>
                  {isAdmin && (
                    <div className="flex gap-2 text-sm">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setEditingCategory(category)}
                        aria-label={`Edit category ${category.name}`}
                      >
                        Edit
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setActive.mutate(category)}
                        aria-label={`${category.is_active ? "Deactivate" : "Reactivate"} category ${category.name}`}
                      >
                        {category.is_active ? "Deactivate" : "Reactivate"}
                      </Button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
            <Pagination
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
            />
          </div>
        );
      })()}

      {/* Modals for Create and Edit */}
      <CategoryFormModal
        open={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
      />

      <CategoryFormModal
        open={editingCategory !== null}
        category={editingCategory}
        onClose={() => setEditingCategory(null)}
      />
    </div>
  );
}
