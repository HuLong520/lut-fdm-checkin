import { flexRender, getCoreRowModel, useReactTable, type ColumnDef } from "@tanstack/react-table"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { SignRecord } from "@/lib/types"

export interface RecordRow extends SignRecord {
  status: string
}

const columns: ColumnDef<RecordRow>[] = [
  { accessorKey: "signDate", header: "日期" },
  {
    accessorKey: "status",
    header: "状态",
    cell: ({ row }) => (
      <Badge variant={row.original.status === "已签" ? "success" : row.original.status === "未签" ? "warning" : "muted"}>
        {row.original.status}
      </Badge>
    ),
  },
  {
    accessorKey: "taskName",
    header: "任务",
    cell: ({ row }) => <span className="line-clamp-1 max-w-[420px]">{row.original.taskName}</span>,
  },
  {
    accessorKey: "late",
    header: "迟到",
    cell: ({ row }) => row.original.late ?? "—",
  },
  {
    accessorKey: "isMalposition",
    header: "异常位置",
    cell: ({ row }) => row.original.isMalposition ?? "—",
  },
]

export function RecordsTable({
  rows,
  onRowClick,
}: {
  rows: RecordRow[]
  onRowClick?: (row: RecordRow) => void
}) {
  const table = useReactTable({
    data: rows,
    columns,
    getCoreRowModel: getCoreRowModel(),
  })

  return (
    <div className="overflow-hidden rounded-xl border bg-card">
      <Table>
        <TableHeader>
          {table.getHeaderGroups().map((group) => (
            <TableRow key={group.id}>
              {group.headers.map((header) => (
                <TableHead key={header.id}>
                  {flexRender(header.column.columnDef.header, header.getContext())}
                </TableHead>
              ))}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows.length ? (
            table.getRowModel().rows.map((row) => (
              <TableRow
                key={row.id}
                className={onRowClick ? "cursor-pointer" : undefined}
                onClick={() => onRowClick?.(row.original)}
              >
                {row.getVisibleCells().map((cell) => (
                  <TableCell key={cell.id}>
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </TableCell>
                ))}
              </TableRow>
            ))
          ) : (
            <TableRow>
              <TableCell colSpan={columns.length} className="h-32 text-center text-muted-foreground">
                没有符合条件的记录
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  )
}
