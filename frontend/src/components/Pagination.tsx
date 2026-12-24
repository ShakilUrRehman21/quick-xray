"use client";
import { ChevronLeft, ChevronRight } from "lucide-react";
export function Pagination({ page, hasNext, loading, onChange }: { page:number; hasNext:boolean; loading:boolean; onChange:(page:number)=>void }) {
  if (page === 0 && !hasNext) return null;
  return <div className="qx-pagination">
    <span>Page {page+1}</span><div className="flex gap-2">
      <button className="qx-btn" aria-label="Previous page" disabled={page===0 || loading} onClick={()=>onChange(page-1)}><ChevronLeft size={15}/>Previous</button>
      <button className="qx-btn" aria-label="Next page" disabled={!hasNext || loading} onClick={()=>onChange(page+1)}>Next<ChevronRight size={15}/></button>
    </div>
  </div>;
}
