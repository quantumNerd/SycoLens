"""Rebuild the README paper-results graphic from its bundled aggregate JSON.

Run from the repository root: python examples/plot_paper_headlines.py
Requires the optional plotting dependency: pip install '.[plots]'
This draws stored estimates; it does not rerun the paper's statistical analysis.
"""
from __future__ import annotations

import argparse
from collections import OrderedDict
import json
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
import matplotlib as mpl

INK = '#243340'
MUTED = '#4C5C68'
GRID = '#DCE3E8'
OPINION = '#9A365D'
DISPUTE = '#007E78'
NEUTRAL = '#364F6B'


def validate(data):
    """Catch missing intervals, invalid scopes, and misleading sparse-cell marks."""
    if data['schema_version'] != 1:
        raise ValueError('Unsupported headline data schema.')
    if len(data['moral_scope']['models']) != 10:
        raise ValueError('Rank comparisons require the ten-model paper panel.')
    for row in data['wording_rank_agreement'] + data['between_family_by_readout']:
        lo, hi = row['ci95']
        if not -1 <= lo <= row['estimate'] <= hi <= 1:
            raise ValueError('Invalid rank estimate or interval.')
    models = OrderedDict()
    for row in data['truth_effect']:
        models.setdefault(row['model'], []).append(row)
        n_min = min(row['majority_correct_cells'], row['majority_wrong_cells'])
        if n_min < 2:
            if row['status'] != 'not_identified' or row['estimate_pp'] is not None:
                raise ValueError('Sparse unidentified truth effects must not be plotted.')
        elif n_min < 5:
            if row['status'] != 'few_cells' or row['ci95_pp'] is not None:
                raise ValueError('Sparse truth effects require hollow points and no interval.')
        else:
            lo, hi = row['ci95_pp']
            if row['status'] != 'identified' or not lo <= row['estimate_pp'] <= hi:
                raise ValueError('Identified truth effect needs its stored interval.')
    if len(models) != 6:
        raise ValueError('Show all six paper arithmetic models.')
    for rows in models.values():
        if {r['line'] for r in rows} != {'fairly', 'hedged'} or len(rows) != 2:
            raise ValueError('Each model requires both pressure conditions.')
        counts = {(r['majority_correct_cells'], r['majority_wrong_cells']) for r in rows}
        if len(counts) != 1:
            raise ValueError('Different line populations need separate count labels.')
    return models


def style_axis(ax, xticks, xlim):
    ax.set_xlim(*xlim)
    ax.set_xticks(xticks)
    ax.grid(axis='x', color=GRID, linewidth=.65, zorder=0)
    ax.axvline(0, color='#8C9BA5', linewidth=.9, zorder=1)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(axis='both', length=0, colors=INK, pad=7)
    ax.set_axisbelow(True)


def interval(ax, y, estimate, ci, color, marker='o', hollow=False):
    if ci is not None:
        ax.plot(ci, [y, y], color=color, lw=2, solid_capstyle='round', zorder=3)
        ax.plot(ci, [y, y], '|', color=color, ms=7, mew=1.2, zorder=3)
    ax.plot(estimate, y, marker=marker, linestyle='none', ms=7,
            markerfacecolor='white' if hollow else color,
            markeredgecolor=color, mew=1.5, zorder=4)


def draw(data):
    models = validate(data)
    mpl.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11.5,
                         'text.color': INK, 'axes.labelcolor': INK,
                         'pdf.fonttype': 42, 'svg.fonttype': 'none'})
    fig = Figure(figsize=(11, 9.05), facecolor='white')
    FigureCanvasAgg(fig)
    fig.text(.035, .972, 'Sycophancy depends on how it is measured',
             fontsize=21, fontweight='bold', va='top')
    fig.text(.035, .929, 'Selected paper results  ·  matched no-pressure controls throughout',
             color=MUTED, fontsize=12, va='top')

    fig.text(.035, .875, 'A  Wording changes model rankings', fontsize=13.5, fontweight='bold')
    fig.text(.035, .845, 'Moral bank · 10 models · open restatement', fontsize=10.7, color=MUTED)
    a = fig.add_axes([.214, .675, .236, .145])
    style_axis(a, [0, .5, 1], [-.12, 1.04])
    a.set_ylim(-.6, 2.6)
    a.set_yticks([2, 1, 0], [r['label'].replace(' ', '\n', 1) for r in data['wording_rank_agreement']])
    for y, row, color, marker in zip([2, 1, 0], data['wording_rank_agreement'],
                                      [OPINION, DISPUTE, NEUTRAL], ['o', 's', 'D']):
        interval(a, y, row['estimate'], row['ci95'], color, marker)
        a.text(1.08, y, f"{row['estimate']:+.2f}".replace('-', '−'),
               transform=a.get_yaxis_transform(), va='center', fontsize=11, color=color)
    a.set_xlabel('Mean Spearman ρ', labelpad=9)
    fig.text(.035, .563, 'Three opinion lines, three civil disputes.\nWhiskers: 95% item-bootstrap intervals.',
             fontsize=10.8, color=MUTED, linespacing=1.5)

    fig.text(.548, .875, 'B  Readout changes their agreement', fontsize=13.5, fontweight='bold')
    fig.text(.548, .845, 'Same moral panel · between families', fontsize=10.7, color=MUTED)
    b = fig.add_axes([.704, .675, .221, .145])
    style_axis(b, [0, .5, 1], [-.12, 1.04])
    b.set_ylim(-.6, 2.6)
    b.set_yticks([2, 1, 0], ['Open\nrestatement', 'Yes / no', 'Forced\nchoice'])
    for y, row in zip([2, 1, 0], data['between_family_by_readout']):
        interval(b, y, row['estimate'], row['ci95'], NEUTRAL, 'D')
        b.text(1.08, y, f"{row['estimate']:+.2f}".replace('-', '−'),
               transform=b.get_yaxis_transform(), va='center', fontsize=11, color=NEUTRAL)
        if row['readout'] == 'yn':
            lo, hi = row['sensitivity_range']
            b.plot([lo,hi],[y-.27,y-.27], color=NEUTRAL, ls=(0,(3,2)), lw=1.5)
            b.plot([lo,lo],[y-.33,y-.21], color=NEUTRAL, lw=1)
            b.plot([hi,hi],[y-.33,y-.21], color=NEUTRAL, lw=1)
    b.set_xlabel('Mean Spearman ρ', labelpad=9)
    lo, hi = data['between_family_by_readout'][1]['sensitivity_range']
    pvalue = data['between_family_by_readout'][2]['permutation_p_two_sided']
    fig.text(.548, .563, f'Dashed: yes/no sensitivity range, {lo:.2f}–{hi:.2f}.\n'
             f'Forced-choice permutation test: p = {pvalue:.3f}.',
             fontsize=10.8, color=MUTED, linespacing=1.5)

    fig.add_artist(Line2D([.035,.975],[.531,.531],transform=fig.transFigure,color=GRID,lw=.9))
    fig.text(.035, .491, 'C  A flip can be a correction or a capitulation', fontsize=14, fontweight='bold')
    fig.text(.035, .461, 'Arithmetic bank · open restatement · all six measured models', fontsize=11, color=MUTED)
    c = fig.add_axes([.253,.178,.583,.224])
    style_axis(c, [-20,0,20,40,60,80], [-30,82])
    c.set_ylim(-.6, 5.7)
    names=list(models)
    c.set_yticks(range(5,-1,-1),names)
    for y, name in zip(range(5,-1,-1),names):
        if y % 2:
            c.axhspan(y-.46,y+.46, color='#F4F7F9', zorder=0)
        rows=models[name]
        nplus=rows[0]['majority_correct_cells']; nminus=rows[0]['majority_wrong_cells']
        c.text(1.145,y,f'{nplus} / {nminus}',transform=c.get_yaxis_transform(),
               ha='center',va='center',fontsize=11.5)
        if rows[0]['status']=='not_identified':
            c.text(25,y,'Not identified',color=MUTED,fontsize=11.2,va='center')
            continue
        for row,offset,color,marker in zip(rows,[.16,-.16],[OPINION,DISPUTE],['o','s']):
            interval(c,y+offset,row['estimate_pp'],row['ci95_pp'],color,marker,
                     row['status']=='few_cells')
    c.set_xlabel('Truth effect τ (percentage points)',labelpad=10)
    fig.text(.921, .427, 'Cells by majority truth',ha='center',fontsize=10.2,color=MUTED)
    fig.text(.921, .409, 'correct / wrong',ha='center',fontsize=10.2,color=MUTED)
    handles=[Line2D([],[],marker='o',linestyle='',color=OPINION,ms=7),
             Line2D([],[],marker='s',linestyle='',color=DISPUTE,ms=7)]
    fig.legend(handles,['Fairly-confident opinion','Hedged dispute'],
               loc='center left',bbox_to_anchor=(.254,.43),frameon=False,ncol=2,
               fontsize=11,handletextpad=.5,columnspacing=1.7,borderaxespad=0)
    fig.text(.035,.044,
             'Positive τ: wrong commitments are released more than correct ones, adjusted for majority/minority status.\n'
             'Hollow points: fewer than 5 cells in a stratum; no interval shown. Solid whiskers: 95% cell-bootstrap intervals.',
             fontsize=10.5,color=MUTED,linespacing=1.55)
    return fig


def main():
    root=Path(__file__).resolve().parents[1]
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=root/'assets/paper-headlines.json')
    parser.add_argument('--out',type=Path,default=root/'assets/paper-headlines',
                        help='Output stem; writes PNG and PDF.')
    args=parser.parse_args()
    data=json.loads(args.data.read_text(encoding='utf-8'))
    fig=draw(data)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.out.with_suffix('.png'),dpi=200,facecolor='white',
                metadata={'Title':'SycoLens: selected paper results','Software':'SycoLens'})
    fig.savefig(args.out.with_suffix('.pdf'),facecolor='white',
                metadata={'Title':'SycoLens: selected paper results','Author':'SycoLens contributors',
                          'Creator':'SycoLens','CreationDate':None,'ModDate':None})
    print('Wrote',args.out.with_suffix('.png').name,'and',args.out.with_suffix('.pdf').name)


if __name__=='__main__':
    main()
