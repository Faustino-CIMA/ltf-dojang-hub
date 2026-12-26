"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { Input } from "@/components/ui/input";
import {
  ListActionsRow,
  ListPagination,
  PageSizeSelect,
} from "@/components/ui/list-page-chrome";
import { displayPageSize } from "@/lib/list-page";
import {
  FinanceOrder,
  Member,
  modulePurchaseLineTotal,
  modulePurchaseUnitPrice,
  orderItemLabel,
  orderItemMemberDisplay,
  orderItemsAreClubFees,
  orderItemsAreModulePurchases,
  orderItemYearLabel,
} from "@/lib/ltf-finance-api";

type InvoiceItemRow = {
  id: number;
  itemLabel: string;
  memberName: string;
  ltfLicenseId: string;
  year: string;
  quantity: number;
  unitPrice: string;
  lineTotal: string;
  credited: string;
};

export function InvoiceLineItemsSection({
  order,
  members,
  unknownMemberLabel,
  labels,
}: {
  order: FinanceOrder | null;
  members: Array<Pick<Member, "id" | "first_name" | "last_name"> & { ltf_licenseid?: string }>;
  unknownMemberLabel: string;
  labels: {
    title: string;
    itemLabel: string;
    memberLabel: string;
    licenseLabel: string;
    yearLabel: string;
    quantityLabel: string;
    unitPriceLabel: string;
    lineTotalLabel: string;
    creditedLabel: string;
    pageLabel: (values: { current: number; total: number }) => string;
    previousLabel: string;
    nextLabel: string;
  };
}) {
  const common = useTranslations("Common");
  const [searchInput, setSearchInput] = useState("");
  const [pageSize, setPageSize] = useState("50");
  const [currentPage, setCurrentPage] = useState(1);

  const memberById = useMemo(() => {
    return members.reduce<Record<number, (typeof members)[number]>>((acc, member) => {
      acc[member.id] = member;
      return acc;
    }, {});
  }, [members]);

  const items = useMemo<InvoiceItemRow[]>(() => {
    if (!order) {
      return [];
    }
    return (order.items ?? []).map((item) => {
      const display = orderItemMemberDisplay(item, memberById, unknownMemberLabel);
      return {
        id: item.id,
        itemLabel: orderItemLabel(item),
        memberName: display.name,
        ltfLicenseId: display.ltfLicenseId,
        year: orderItemYearLabel(item),
        quantity: item.quantity,
        unitPrice: modulePurchaseUnitPrice(item, order.currency),
        lineTotal: modulePurchaseLineTotal(item, order.currency),
        credited: item.credited ? item.credit_number || labels.creditedLabel : "",
      };
    });
  }, [order, memberById, unknownMemberLabel, labels.creditedLabel]);

  const query = searchInput.trim().toLowerCase();
  const filtered = useMemo(() => {
    if (!query) {
      return items;
    }
    return items.filter((row) =>
      [row.itemLabel, row.memberName, row.ltfLicenseId, row.year, row.credited]
        .join(" ")
        .toLowerCase()
        .includes(query),
    );
  }, [items, query]);

  const resolvedPageSize = displayPageSize(pageSize, filtered.length);
  const totalPages = Math.max(1, Math.ceil(filtered.length / resolvedPageSize) || 1);
  const page = Math.min(currentPage, totalPages);
  const visible = filtered.slice((page - 1) * resolvedPageSize, page * resolvedPageSize);
  const modulePurchase = orderItemsAreModulePurchases(order?.items);
  const feeOnly = orderItemsAreClubFees(order?.items);
  const columns = modulePurchase
    ? [
        { key: "itemLabel", header: labels.itemLabel },
        { key: "quantity", header: labels.quantityLabel },
        { key: "unitPrice", header: labels.unitPriceLabel },
        { key: "lineTotal", header: labels.lineTotalLabel },
        { key: "credited", header: labels.creditedLabel },
      ]
    : feeOnly
      ? [
          { key: "itemLabel", header: labels.itemLabel },
          { key: "quantity", header: labels.quantityLabel },
          { key: "credited", header: labels.creditedLabel },
        ]
      : [
          { key: "memberName", header: labels.memberLabel },
          { key: "ltfLicenseId", header: labels.licenseLabel },
          { key: "year", header: labels.yearLabel },
          { key: "quantity", header: labels.quantityLabel },
          { key: "credited", header: labels.creditedLabel },
        ];

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-section text-foreground">
          {labels.title}
          <span className="ml-2 text-sm font-normal text-muted">
            {common("invoiceItemsCount", { count: items.length })}
          </span>
        </h2>
        <div className="flex flex-wrap items-end gap-2">
          <Input
            className="w-full max-w-xs"
            placeholder={common("invoiceItemsSearchPlaceholder")}
            aria-label={common("invoiceItemsSearchPlaceholder")}
            value={searchInput}
            onChange={(event) => {
              setSearchInput(event.target.value);
              setCurrentPage(1);
            }}
          />
          <PageSizeSelect
            value={pageSize}
            onChange={(value) => {
              setPageSize(value);
              setCurrentPage(1);
            }}
            ariaLabel={common("rowsPerPageLabel")}
            allLabel={common("rowsPerPageAll")}
          />
        </div>
      </div>
      {filtered.length === 0 ? (
        <p className="text-sm text-muted">{common("invoiceItemsSearchEmpty")}</p>
      ) : (
        <>
          <ListActionsRow
            pagination={
              <ListPagination
                currentPage={page}
                totalPages={totalPages}
                onPrevious={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
                onNext={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
                pageLabel={labels.pageLabel({ current: page, total: totalPages })}
                previousLabel={labels.previousLabel}
                nextLabel={labels.nextLabel}
              />
            }
          />
          <EntityTable columns={columns} rows={visible} />
        </>
      )}
    </section>
  );
}
