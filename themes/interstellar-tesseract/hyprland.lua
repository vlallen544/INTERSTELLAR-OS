-- Interstellar OS: appearance only. User bindings and layout are preserved.
local active = { colors = { "rgba(51456Fff)", "rgba(D5A36Acc)" }, angle = 45 }
local inactive = "rgba(40354Ebb)"
hl.config({
  general = { gaps_in = 6, gaps_out = 12, border_size = 1,
    col = { active_border = active, inactive_border = inactive } },
  decoration = { rounding = 6,
    shadow = { enabled = true, range = 12, render_power = 3, color = "rgba(51456F18)" },
    blur = { enabled = true, size = 3, passes = 1, vibrancy = 0.08 } },
  group = { col = { border_active = active, border_inactive = inactive } },
})
-- Short fades use Omarchy's existing curves and honor its animations toggle.
hl.animation({ leaf = "border", enabled = true, speed = 2, bezier = "easeOutQuint" })
hl.animation({ leaf = "fade", enabled = true, speed = 2, bezier = "quick" })
