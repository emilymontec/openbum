export type ManuscriptStatus = "active" | "archived";
export type VersionType = "auto" | "manual" | "restore";
export type DiffOp = "equal" | "insert" | "delete";

export interface Book {
  id: string;
  story_id: string;
  title: string;
  position: number;
  status: ManuscriptStatus;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface Chapter {
  id: string;
  story_id: string;
  book_id: string | null;
  title: string;
  position: number;
  status: ManuscriptStatus;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface Scene {
  id: string;
  story_id: string;
  chapter_id: string;
  title: string;
  content: string;
  position: number;
  word_count: number;
  notes: string | null;
  source_conversation_id: string | null;
  status: ManuscriptStatus;
  version: number;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface TextVersion {
  id: string;
  story_id: string;
  scene_id: string;
  checksum: string;
  version_type: VersionType;
  label: string | null;
  parent_version_id: string | null;
  created_at: string;
}

export interface TextVersionDetail extends TextVersion {
  content: string;
}

export interface DiffLine {
  op: DiffOp;
  text: string;
}

export interface CompareVersionsResult {
  from_version_id: string;
  to_version_id: string;
  lines: DiffLine[];
}

export type ManuscriptExportFormat = "markdown" | "txt" | "docx" | "pdf" | "epub";

export interface ManuscriptExportSelection {
  format?: ManuscriptExportFormat;
  chapterIds?: string[];
  sceneIds?: string[];
}

export interface ManuscriptExportFile {
  blob: Blob;
  filename: string;
}

export interface SceneSearchHit {
  scene: Scene;
  excerpt: string;
}

export interface CreateBookInput {
  title: string;
  position?: number;
}

export interface UpdateBookInput {
  title?: string;
  position?: number;
}

export interface CreateChapterInput {
  title: string;
  book_id?: string | null;
  position?: number;
}

export interface UpdateChapterInput {
  title?: string;
  book_id?: string | null;
  position?: number;
}

export interface CreateSceneInput {
  title: string;
  content?: string;
  position?: number;
  notes?: string | null;
  source_conversation_id?: string | null;
}

export interface UpdateSceneMetaInput {
  title?: string;
  position?: number;
  notes?: string | null;
}

export interface SaveSceneContentInput {
  content: string;
  version: number;
  checkpoint?: boolean;
  label?: string | null;
}

export interface SaveSceneContentResult {
  scene: Scene;
  checkpoint_created: boolean;
  version_id: string | null;
}

export interface RestoreVersionInput {
  label?: string | null;
}
