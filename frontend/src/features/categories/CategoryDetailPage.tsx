import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type Category } from "../../api/client";
import { NotFoundState } from "../../components/NotFoundState";
import { Card } from "../../components/ui/Card";
import { Button } from "../../components/ui/Button";
import { Skeleton } from "../../components/ui/Skeleton";

export default function CategoryDetailPage() {
  const { id } = useParams<{ id: string }>();
  const categoryId = id ? Number(id) : NaN;

  const { data: category, isLoading, isError } = useQuery({
    queryKey: ["categories", categoryId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/categories/{category_id}", {
        params: { path: { category_id: categoryId } },
      });
      if (error) throw new Error("Category not found");
      return data as Category;
    },
    enabled: !isNaN(categoryId),
  });

  if (isNaN(categoryId) || isError) {
    return (
      <NotFoundState
        title="Category Not Found"
        message="The requested category does not exist or has been deleted."
        backTo="/categories"
        backLabel="Back to Categories"
      />
    );
  }

  if (isLoading || !category) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 p-8">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
      </div>
    );
  }

  return (
    <Card elev="raised" className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center justify-between border-b border-gray-100 pb-4">
        <div>
          <h1 className="text-xl font-bold text-gray-900">{category.name}</h1>
          <p className="text-sm text-gray-500">Category #{category.id}</p>
        </div>
        <Link to="/categories">
          <Button variant="secondary" size="sm">
            Back to Categories
          </Button>
        </Link>
      </div>

      <div className="space-y-4 text-sm">
        <div>
          <span className="font-semibold text-gray-700">Approval Required: </span>
          <span className="text-gray-600">
            {category.needs_approval ? "Yes" : "No"}
          </span>
        </div>
        <div>
          <span className="font-semibold text-gray-700">Status: </span>
          <span
            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
              category.is_active
                ? "bg-green-100 text-green-800"
                : "bg-gray-100 text-gray-800"
            }`}
          >
            {category.is_active ? "Active" : "Inactive"}
          </span>
        </div>
      </div>
    </Card>
  );
}
