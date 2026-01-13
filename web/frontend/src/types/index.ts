export interface Task {
  task_id: string
  mode?: 'inspiration' | 'theme' | 'script'
  content?: string
  theme?: string  // 保持向后兼容
  style_prefix: string
  enable_rag?: boolean
  enable_crag?: boolean
  auto_approve?: boolean
  status: 'pending' | 'processing' | 'completed' | 'failed'
  progress: number
  current_step: string
  current_stage?: string
  stages_completed?: string[]
  created_at: string
  updated_at: string
  result?: {
    final_video_path: string
    video_url: string
  }
  error?: string
  
  // Stage 1: 概念设计
  concept_design?: {
    core_theme: string
    theme_statement: string
    emotional_goal: string
    genre: string
    tone: string
    characters: Array<{
      name: string
      role: string
      description: string
    }>
  }
  
  // Stage 3: 剧本
  script?: {
    content: string
    scenes: string[]
    has_character: boolean
  }
  
  // Stage 4: 情绪板
  mood_board?: {
    color_palette: string[]
    style_keywords: string[]
    mood_images: string[]
    visual_style_guide?: string
  }
  
  // Stage 5: 角色三视图
  character_view?: {
    character_view_path: string | null
    character_description: string
  }
  
  // Stage 6: 关键帧
  keyframes?: Array<{
    scene_index: number
    description: string
    image_path: string | null
  }>
}

export interface TaskCreationData {
  mode: 'inspiration' | 'theme' | 'script'
  content: string
  stylePrefix: string
  enableRAG: boolean
  enableCRAG: boolean
  autoApprove: boolean
}
