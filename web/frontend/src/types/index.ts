export interface Task {
  task_id: string
  theme: string
  style_prefix: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  progress: number
  current_step: string
  created_at: string
  updated_at: string
  result?: {
    final_video_path: string
    video_url: string
  }
  error?: string
  script?: {
    content: string
    scenes: string[]
    has_character: boolean
  }
  mood_board?: {
    color_palette: string[]
    style_keywords: string[]
    mood_images: string[]
  }
  keyframes?: Array<{
    scene_index: number
    description: string
    image_path: string | null
  }>
}
