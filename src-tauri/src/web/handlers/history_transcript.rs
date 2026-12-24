//! HTTP handlers for `commands::history_transcript` (task A24): `POST
//! /api/conversation_history_*`, answered by the same `_core` fns as the
//! Tauri commands. Not relay-forbidden: they read history, like the
//! conversation detail.

use std::sync::Arc;

use axum::extract::Extension;
use axum::routing::post;
use axum::{Json, Router};
use codeg_protocol::agent::{AgentInstanceId, OlderCursor, TranscriptPage, TranscriptSnapshot};
use serde::Deserialize;

use crate::app_error::AppCommandError;
use crate::app_state::AppState;
use crate::commands::history_transcript as commands;
use crate::models::agent::AgentType;

/// This module's routes, merged into the authenticated API router.
pub fn routes() -> Router {
    Router::new()
        .route(
            "/conversation_history_transcript",
            post(conversation_history_transcript),
        )
        .route(
            "/conversation_history_transcript_page",
            post(conversation_history_transcript_page),
        )
        .route(
            "/conversation_history_session_transcript",
            post(conversation_history_session_transcript),
        )
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TranscriptParams {
    pub conversation_id: i32,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PageParams {
    pub conversation_id: i32,
    pub cursor: OlderCursor,
    #[serde(default)]
    pub limit: Option<u32>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SessionParams {
    pub agent_type: AgentType,
    pub session_id: String,
    #[serde(default)]
    pub instance: Option<AgentInstanceId>,
}

pub async fn conversation_history_transcript(
    Extension(state): Extension<Arc<AppState>>,
    Json(params): Json<TranscriptParams>,
) -> Result<Json<TranscriptSnapshot>, AppCommandError> {
    commands::conversation_history_transcript_core(
        &state.db,
        &state.data_dir,
        params.conversation_id,
    )
    .await
    .map(Json)
}

pub async fn conversation_history_transcript_page(
    Extension(state): Extension<Arc<AppState>>,
    Json(params): Json<PageParams>,
) -> Result<Json<TranscriptPage>, AppCommandError> {
    commands::conversation_history_transcript_page_core(
        &state.db,
        &state.data_dir,
        params.conversation_id,
        params.cursor,
        params.limit,
    )
    .await
    .map(Json)
}

pub async fn conversation_history_session_transcript(
    Extension(state): Extension<Arc<AppState>>,
    Json(params): Json<SessionParams>,
) -> Result<Json<TranscriptSnapshot>, AppCommandError> {
    commands::conversation_history_session_transcript_core(
        &state.db,
        &state.data_dir,
        params.agent_type,
        params.session_id,
        params.instance,
    )
    .await
    .map(Json)
}
