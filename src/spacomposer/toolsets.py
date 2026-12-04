"""Lightweight capability catalog used by the planner.

The planner only needs stable names and descriptions. Heavy scientific tool
implementations belong to a separate execution adapter and are intentionally
not imported by the public planning package.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolsetSpec:
    name: str
    description: str
    tools: tuple[str, ...]
    requires: tuple[str, ...] = ()


def _spec(name: str, description: str, tools: str, requires: tuple[str, ...] = ()) -> ToolsetSpec:
    return ToolsetSpec(name, description, tuple(tools.split()), requires)


TOOLSET_CATALOG: dict[str, ToolsetSpec] = {
    "scanpy_basic": _spec(
        "scanpy_basic", "Basic expression QC, normalization, representation, clustering, markers, and export.",
        "scanpy_load_data scanpy_describe_adata scanpy_calculate_qc scanpy_filter_qc scanpy_normalize_log1p scanpy_select_hvg scanpy_run_pca scanpy_build_neighbors scanpy_run_umap scanpy_run_leiden scanpy_rank_markers scanpy_plot_qc scanpy_plot_embedding scanpy_save_h5ad",
        ("scanpy", "anndata"),
    ),
    "squidpy_spatial": _spec(
        "squidpy_spatial", "Spatial graphs, neighborhoods, co-occurrence, point patterns, autocorrelation, and plots.",
        "squidpy_validate_spatial_schema squidpy_build_spatial_graph squidpy_nhood_enrichment squidpy_interaction_matrix squidpy_centrality_scores squidpy_co_occurrence squidpy_ripley squidpy_spatial_autocorr squidpy_summarize_spatial_results squidpy_plot_spatial_graph squidpy_plot_nhood_enrichment squidpy_plot_interaction_matrix squidpy_plot_centrality_scores squidpy_plot_co_occurrence squidpy_plot_ripley squidpy_plot_spatial_autocorr",
        ("squidpy", "anndata"),
    ),
    "scanpy_advanced": _spec(
        "scanpy_advanced", "Batch-balanced representations, reference label transfer, and gene-signature scoring.",
        "harmony_transfer_labels scanpy_bbknn scanpy_ingest scanpy_score_genes",
        ("scanpy", "anndata", "harmonypy", "bbknn"),
    ),
    "liana_communication": _spec(
        "liana_communication", "Expression-supported ligand-receptor communication ranking and visualization.",
        "liana_rank_aggregate liana_plot_dotplot", ("liana", "scanpy", "anndata"),
    ),
    "decoupler_activity": _spec(
        "decoupler_activity", "Pathway or regulatory activity scoring with explicit networks.",
        "decoupler_pathway_activity", ("decoupler", "anndata"),
    ),
    "hotspot_modules": _spec(
        "hotspot_modules", "Spatially autocorrelated genes and local-correlation modules.",
        "hotspot_spatial_modules", ("hotspot", "anndata"),
    ),
    "pydeseq2_bulk": _spec(
        "pydeseq2_bulk", "Sample-level negative-binomial differential expression from raw counts.",
        "pydeseq2_differential_expression", ("pydeseq2", "anndata"),
    ),
    "sccoda_composition": _spec(
        "sccoda_composition", "Sample-level cell-type composition analysis.",
        "sccoda_compositional_analysis", ("pertpy", "anndata"),
    ),
    "pyscenic_regulatory": _spec(
        "pyscenic_regulatory", "Candidate TF-target inference and regulon activity scoring.",
        "pyscenic_infer_grn pyscenic_regulon_activity", ("pyscenic", "anndata"),
    ),
    "moscot_transport": _spec(
        "moscot_transport", "Transport, mapping, alignment, translation, and spatiotemporal correspondence.",
        "moscot_prepare_problem moscot_solve_problem moscot_cell_transition moscot_apply_transport moscot_prepare_lineage_problem moscot_prepare_alignment_problem moscot_align_slices moscot_prepare_mapping_problem moscot_impute_spatial_expression moscot_mapping_feature_correlation moscot_spatial_correspondence moscot_prepare_translation_problem moscot_translate moscot_translation_foscttm moscot_cross_domain_transition moscot_plot_cell_transition moscot_plot_transport",
        ("moscot", "anndata"),
    ),
    "cellrank_dynamics": _spec(
        "cellrank_dynamics", "Transition kernels, macrostates, fate probabilities, drivers, and trends.",
        "cellrank_velocity_kernel cellrank_pseudotime_kernel cellrank_cytotrace_kernel cellrank_realtime_kernel cellrank_create_gpcca cellrank_fit_gpcca cellrank_identify_states cellrank_compute_fate_probabilities cellrank_lineage_drivers cellrank_plot_fate_probabilities cellrank_plot_aggregate_fate_probabilities cellrank_plot_lineage_drivers cellrank_plot_driver_correlation cellrank_plot_states cellrank_plot_gene_trends cellrank_plot_gene_trend_heatmap cellrank_cluster_gene_trends",
        ("cellrank", "anndata"),
    ),
    "tensor_cell2cell_temporal": _spec(
        "tensor_cell2cell_temporal", "Cross-context or cross-time communication tensor factorization.",
        "tensor_cell2cell_build tensor_cell2cell_evaluate_ranks tensor_cell2cell_factorize tensor_cell2cell_summarize_factors tensor_cell2cell_plot_factors",
        ("cell2cell", "tensorly"),
    ),
    "mefisto_temporal": _spec(
        "mefisto_temporal", "Smooth temporal gene programs and latent factors.",
        "mefisto_prepare_data mefisto_fit_model mefisto_summarize_factors mefisto_plot_temporal_factors",
        ("mofapy2", "anndata"),
    ),
    "spateo_spatiotemporal": _spec(
        "spateo_spatiotemporal", "Slice alignment, 3D reconstruction, morphology, and morphofields.",
        "spateo_identify_spatially_variable_genes spateo_plot_spatially_variable_genes spateo_paste_align_slices spateo_morpho_align_slices spateo_stack_aligned_slices spateo_construct_point_cloud spateo_reconstruct_surface spateo_summarize_3d_morphology spateo_plot_3d_model spateo_map_cell_directions spateo_reconstruct_morphofield spateo_compute_morphometric_features spateo_predict_morphopath spateo_plot_morphofield spateo_global_refine_alignment spateo_construct_axis_line spateo_construct_backbone spateo_interpolate_3d_expression spateo_animate_3d_models spateo_reconstruct_gp_morphofield",
        ("spateo", "anndata"),
    ),
    "banksy_spatial_clustering": _spec(
        "banksy_spatial_clustering", "Neighbor-augmented spatial clustering and visualization.",
        "banksy_initialize_graph banksy_cluster banksy_plot_clusters", ("banksy", "anndata"),
    ),
    "scvi_multimodal": _spec(
        "scvi_multimodal", "RNA-protein and RNA-ATAC multimodal integration and differential analysis.",
        "multimodal_validate_schema totalvi_train totalvi_export_results totalvi_differential_expression multivi_train multivi_export_results multivi_differential_analysis",
        ("scvi-tools", "torch", "mudata"),
    ),
    "snapatac2_scatac": _spec(
        "snapatac2_scatac",
        "Single-cell ATAC-seq fragment QC, feature matrices, spectral representations, clustering, peak and differential-accessibility analysis, gene activity, motif enrichment, and candidate regulatory networks.",
        "snapatac2_import_fragments snapatac2_fragment_size_metrics snapatac2_tss_enrichment snapatac2_filter_cells snapatac2_add_tile_matrix snapatac2_make_peak_matrix snapatac2_select_features snapatac2_scrublet snapatac2_filter_doublets snapatac2_create_backed_dataset snapatac2_spectral snapatac2_knn snapatac2_umap snapatac2_leiden snapatac2_mnc_correct snapatac2_harmony snapatac2_macs3 snapatac2_merge_peaks snapatac2_marker_regions snapatac2_diff_test snapatac2_make_gene_matrix snapatac2_coverage snapatac2_motif_enrichment snapatac2_init_region_gene_network snapatac2_add_tf_binding snapatac2_link_tf_to_gene snapatac2_add_cor_scores snapatac2_add_regr_scores snapatac2_prune_network snapatac2_pagerank",
        ("snapatac2", "anndata", "polars", "numpy", "scipy", "scikit-learn", "pyfaidx", "rustworkx"),
    ),
    "cell2location_deconvolution": _spec(
        "cell2location_deconvolution", "Reference-informed spatial cell-type abundance estimation.",
        "cell2location_validate_inputs cell2location_train_reference cell2location_export_signatures cell2location_prepare_mapping cell2location_train_mapping cell2location_export_abundance",
        ("cell2location", "scvi-tools", "anndata"),
    ),
    "scvelo_velocity": _spec(
        "scvelo_velocity", "Basic spliced/unspliced RNA velocity workflow.",
        "scvelo_validate_schema scvelo_preprocess scvelo_compute_moments scvelo_estimate_velocity scvelo_build_velocity_graph scvelo_project_velocity scvelo_plot_velocity_embedding",
        ("scvelo", "anndata"),
    ),
    "statistical_analysis": _spec(
        "statistical_analysis", "Bounded trends, grouped comparisons, and cross-validated prediction summaries.",
        "stats_axis_spearman stats_axis_gam ml_train_evaluate ml_explain_features ml_predict",
        ("numpy", "scipy", "scikit-learn"),
    ),
}


def render_catalog() -> str:
    return "\n".join(
        f"- `{spec.name}`: {spec.description}" for spec in TOOLSET_CATALOG.values()
    ) or "(No toolsets available.)"
