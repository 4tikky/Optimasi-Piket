"""Visualisasi Phase 5 dari ekspor CSV aktual."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
FOREST,SAGE,CREAM,CHARCOAL="#183D3D","#93B1A6","#F5F3EB","#263238"
AMBER="#b16d42"
plt.rcParams.update({"figure.facecolor":CREAM,"axes.facecolor":CREAM,"text.color":CHARCOAL,
                     "axes.labelcolor":CHARCOAL,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.titleweight":"bold","font.size":10})


def draw(out,name,title,ylabel,callback,size=(8.8,4.6)):
    fig,ax=plt.subplots(figsize=size,layout="constrained")
    ax.set(title=title,ylabel=ylabel)
    ax.set_axisbelow(True)
    ax.grid(axis="y",alpha=.35,color=SAGE)
    callback(ax)
    fig.savefig(out/f"{name}.png",dpi=160)
    plt.close(fig)


def paired(ax,labels,before,after,legends):
    x=np.arange(len(labels))
    ax.bar(x-.18,before,.36,color=SAGE,label=legends[0])
    ax.bar(x+.18,after,.36,color=FOREST,label=legends[1])
    ax.set_xticks(x,labels)
    ax.legend(frameon=False)


def workflow(ax):
    ax.set_axis_off()
    labels=("Izin diajukan","Keputusan pengurus","Pratinjau kandidat","Revisi terbit","Konfirmasi aktual")
    for i,label in enumerate(labels):
        x=.09+.205*i
        ax.text(x,.62,label,ha="center",va="center",transform=ax.transAxes,fontsize=9,
                bbox={"boxstyle":"round,pad=.43","facecolor":SAGE,"edgecolor":FOREST})
        if i<len(labels)-1:
            ax.annotate("",(x+.135,.62),(x+.075,.62),xycoords="axes fraction",
                        arrowprops={"arrowstyle":"->","color":FOREST})
    ax.text(.5,.25,"Izin terlambat → keputusan eksplisit · Lintas slot → persetujuan per posisi",
            transform=ax.transAxes,ha="center",color=CHARCOAL)
    ax.text(.5,.08,"Diagram ilustratif alur layanan",transform=ax.transAxes,ha="center",fontstyle="italic")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir",type=Path,default=ROOT/"results/phase5")
    root=parser.parse_args().results_dir
    out=root/"figures"
    out.mkdir(parents=True,exist_ok=True)
    regular=pd.read_csv(root/"regular/regular_rescheduling_runs.csv")
    roan=pd.read_csv(root/"roan/roan_rescheduling_runs.csv")
    changes=pd.read_csv(root/"perubahan_jadwal.csv")
    candidates=pd.read_csv(root/"replacement_candidates.csv")
    integration=pd.read_csv(root/"integration/integration_results.csv")

    changed=changes[changes.scenario.eq("S6")].copy()
    def table(ax):
        ax.axis("off")
        display=changed[["assignment_id","previous_worker","replacement_worker"]].copy()
        display.assignment_id=display.assignment_id.str.split(":").str[-2:].str.join(" / ")
        sheet=ax.table(cellText=display.values,colLabels=["Posisi slot","Sebelum","Sesudah"],
                       cellLoc="center",loc="center",colColours=[SAGE]*3)
        sheet.scale(1,2)
        for cell in sheet.get_celld().values():
            cell.set_edgecolor(SAGE)
    draw(out,"01_sebelum_sesudah","S6 · Dua posisi yang berubah akibat izin","",table)

    groups=pd.concat([regular[regular.scenario.isin(["S1","S6"])],roan[roan.scenario.eq("S11")]])
    groups=groups[groups.status.eq("LAYAK") & groups.method.isin(["exact","ga","regenerate"])].copy()
    groups=groups.loc[~(groups.method.eq("exact")&groups.policy.eq("REGENERASI_ANALITIS"))]
    groups["label"]=groups.scenario+" · "+groups.method
    impact=groups.groupby("label",sort=False)[["changed","avoidable","preservation_rate"]].median()
    positions=np.arange(len(impact))
    def changes_plot(ax):
        ax.bar(positions,impact.changed,color=SAGE,label="Total")
        ax.bar(positions,impact.avoidable,color=FOREST,label="Dapat dihindari")
        ax.set_xticks(positions,impact.index,rotation=35,ha="right")
        ax.legend(frameon=False)
    draw(out,"02_total_dan_avoidable","Median perubahan penugasan","Posisi",changes_plot)
    def preservation(ax):
        ax.bar(positions,100*impact.preservation_rate,color=FOREST)
        ax.set_xticks(positions,impact.index,rotation=35,ha="right")
        ax.set_ylim(0,105)
    draw(out,"03_preservasi","Median bagian jadwal yang dipertahankan","Persen",preservation)
    timing=groups.groupby("label",sort=False).runtime_sec.median()
    def timing_plot(ax):
        ax.bar(positions,timing,color=FOREST)
        ax.set_xticks(positions,timing.index,rotation=35,ha="right")
        ax.set_yscale("log")
    draw(out,"04_runtime","Runtime perbaikan · termasuk inisialisasi","Detik (skala log)",timing_plot)

    strict=pd.concat([regular,roan])
    strict=strict[~strict.policy.eq("REGENERASI_ANALITIS") & ~strict.status.eq("TIDAK_BERLAKU")].copy()
    row=regular[(regular.scenario=="S6") & regular.method.isin(["greedy","exact","ga"])]
    rates=row.assign(layak=row.status.eq("LAYAK")).groupby("method").layak.mean()
    draw(out,"05_kelayakan","S6 · Kelayakan ketika kandidat bertumpang tindih","Proporsi run layak",
         lambda ax:ax.bar(rates.index,rates.values,color=[SAGE,FOREST,AMBER]))
    fair=regular[(regular.method=="exact") & regular.scenario.isin(["S1","S5","S6","S14","SB"])].set_index("scenario")
    draw(out,"06_fairness_reguler","Varians frekuensi reguler pada konteks evaluasi yang sama",
         "Varians mentah (lebih rendah lebih baik)",
         lambda ax:paired(ax,fair.index,fair.F_before_raw,fair.F_raw,("Diagnostik jadwal lama","Jadwal revisi")))
    rf=roan[roan.status.eq("LAYAK") & ~roan.policy.eq("REGENERASI_ANALITIS")]
    rf=rf.groupby("scenario").agg(before=("workload_variance_before","median"),after=("B_raw","median"))
    draw(out,"07_fairness_roan","Beban Roan sebelum dan sesudah penempatan",
         "Varians peserta · setelah bersifat proyeksi",
         lambda ax:paired(ax,rf.index,rf.before,rf.after,("Sebelum alokasi","Proyeksi setelah alokasi")))
    common=groups[groups.scenario.isin(["S6","S11"]) & groups.method.isin(["exact","ga"])]
    gaps=common.groupby(["scenario","method"]).fitness_after.median().unstack()
    draw(out,"08_ga_vs_eksak","GA dan eksak pada cakupan mutabel yang sama","Penalti (lebih rendah lebih baik)",
         lambda ax:paired(ax,gaps.index,gaps["ga"],gaps["exact"],("GA repair","Eksak")))

    availability=candidates[candidates.scenario.isin(["S1","S3","S4","S5"])].groupby(
        ["scenario","status"]).size().unstack(fill_value=0)
    def availability_plot(ax):
        base=np.zeros(len(availability))
        for key,color in (("ELIGIBEL",FOREST),("BUTUH_PERSETUJUAN",SAGE),("DITOLAK",AMBER)):
            values=availability[key]
            ax.bar(availability.index,values,bottom=base,label=key.replace("_"," ").title(),color=color)
            base+=values
        ax.legend(frameon=False,loc="upper center",bbox_to_anchor=(.5,-.1),ncol=3)
    draw(out,"09_ketersediaan_kandidat","Kandidat per posisi yang diperiksa","Jumlah catatan kandidat",availability_plot)
    draw(out,"10_workflow","Alur pengelolaan izin dan penggantian","",workflow,(10.5,3.7))

    last=integration[integration.scenario.eq("S15")].iloc[0]
    labels=("Reguler terbit","Reguler selesai","Roan terbit awal","Roan selesai")
    counts=[last.regular_published,last.regular_executions_completed,last.initial_roan,last.roan_executions_completed]
    def integration_plot(ax):
        ax.bar(labels,counts,color=[SAGE,FOREST,SAGE,FOREST])
        ax.bar_label(ax.containers[0],fmt="%.0f",padding=3)
        ax.margins(y=.16)
    draw(out,"11_integrasi","S15 · Publikasi dan penyelesaian aktual","Posisi atau peserta",integration_plot)

    outcome=strict.groupby(["scenario","status"]).size().unstack(fill_value=0)
    outcome=outcome.div(outcome.sum(axis=1),axis=0)
    colors={"LAYAK":FOREST,"TIDAK_LAYAK":AMBER,"BUTUH_PERSETUJUAN":"#b4946c",
            "MENUNGGU_KEPUTUSAN_PENGURUS":"#66897e","PENCARIAN_GAGAL":"#813f3e"}
    def robustness_plot(ax):
        start=np.zeros(len(outcome))
        for name,series in outcome.items():
            ax.bar(outcome.index,series,bottom=start,color=colors[name],label=name.replace("_"," ").title())
            start+=series
        ax.tick_params(axis="x",rotation=40)
        ax.legend(frameon=False,loc="upper center",bbox_to_anchor=(.5,-.20),ncol=3,fontsize=8)
    draw(out,"12_robustness","Kelayakan dan keputusan pengurus pada skenario uji","Proporsi run",robustness_plot,(10.5,5.6))
    print(f"{len(list(out.glob('*.png')))} grafik Phase 5 dibuat.")


if __name__=="__main__":
    main()
