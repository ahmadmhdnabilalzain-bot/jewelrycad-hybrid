"""Print compact summary of measure_stl JSONs. usage: summarize.py <measure_dir>"""
import json, sys, glob, os
for f in sorted(glob.glob(os.path.join(sys.argv[1], '*.json'))):
    r = json.load(open(f)); g = r.get('ring') or {}
    p = g.get('mid_section_profile_deg_from_bottom', {})
    prof = {k: (v or {}).get('thickness') for k, v in p.items()}
    print(f"### {os.path.basename(f)}\n tri={r['triangles']} scale={r['scale_note']} ext={r['extents_mm']} wt={r['whole_watertight']} comps={r['component_count']} metal={r['metal_components']} metal_wt={r['metal_components_all_watertight']} stones={r['stone_like_components']} stone_sizes={r['stone_sizes_mm_max_extent'][:12]} debris={r['tiny_debris_shells_under_0.8mm']}")
    print(f" vol={r['metal_volume_mm3_sum_of_closed_shells']} w18={r['metal_weight_g']['gold_18k_yellow']} w14={r['metal_weight_g']['gold_14k_yellow']} ag={r['metal_weight_g']['silver_925']}")
    print(' ring:', {k: v for k, v in g.items() if k not in ('mid_section_profile_deg_from_bottom',)})
    print(' profile:', prof)
    print(' wall:', r.get('wall_thickness_largest_metal_component'))
    print(' comps:', [(c['faces'], c['watertight'], c['volume_mm3'], c['extents_mm'], c['convexity'], c.get('stone_like')) for c in r['largest_metal_components']])
