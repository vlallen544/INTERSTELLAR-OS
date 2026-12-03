-- Interstellar OS: appearance only. User bindings and layout are preserved.
local active = { colors = { "rgba(27657Aff)", "rgba(A8B9BCcc)" }, angle = 45 }
local inactive = "rgba(315564bb)"
hl.config({
  general = { gaps_in = 7, gaps_out = 14, border_size = 1,
    col = { active_border = active, inactive_border = inactive } },
  decoration = { rounding = 14,
    shadow = { enabled = true, range = 12, render_power = 3, color = "rgba(27657A18)" },
    blur = { enabled = true, size = 3, passes = 1, vibrancy = 0.08 } },
  group = { col = { border_active = active, border_inactive = inactive } },
})
-- Short fades use Omarchy's existing curves and honor its animations toggle.
hl.animation({ leaf = "border", enabled = true, speed = 2, bezier = "easeOutQuint" })
hl.animation({ leaf = "fade", enabled = true, speed = 2, bezier = "quick" })
