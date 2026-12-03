# Run from project root: Rscript src/charts.R
suppressPackageStartupMessages({library(ggplot2); library(dplyr); library(readr); library(tidyr); library(scales); library(bertheme)})

BLUE <- "#0154C3"; ORANGE <- "#FF790F"; NAVY <- "#002E60"; LBLUE <- "#0F76FF"; MAROON <- "#61223B"; GOLD <- "#b79962"
# diverging scale from core_divergent: blue (neg) -> near-white (0) -> orange (pos)
DIV3 <- c("#002e60", "#6194dd", "#f2f4f3", "#fed3a0", "#FF790F")
BS <- 8.5

d  <- read_csv("outputs/sa_ism_data.csv", show_col_types = FALSE) |> mutate(date = as.Date(paste0(date, "-01")))
cs <- read_csv("outputs/sa_category_states.csv", show_col_types = FALSE, col_types = cols(code = col_character())) |>
  mutate(date = as.Date(paste0(date, "-01")))
dir.create("outputs/charts", showWarnings = FALSE, recursive = TRUE)

th <- function() theme_ber(base_size = BS, base_family = "sans", title_family = "sans") +
  theme(plot.margin = margin(4, 6, 2, 4), legend.margin = margin(0, 0, 0, 0), legend.key.width = unit(0.7, "cm"), legend.key.height = unit(3, "mm"),
        legend.box.margin = margin(-2, 0, 0, 0))
save <- function(p, name, w, h) {
  ggsave(sprintf("outputs/charts/%s.svg", name), p, width = w, height = h, units = "mm", device = svglite::svglite)
  ggsave(sprintf("outputs/charts/%s.png", name), p, width = w, height = h, units = "mm", dpi = 300)
}
b <- d |> filter(!is.na(ismi_headline_ar1_k3))
start <- min(b$date)
xdate <- scale_x_date(date_breaks = "1 year", date_labels = "%Y", expand = expansion(mult = c(0.01, 0.01)))

# a. hero ------------------------------------------------------------------
m  <- max(abs(b$ismi_headline_ar1_k3), na.rm = TRUE) * 1.1
c0 <- floor(min(b$cpi_yoy, 3)); c1 <- ceiling(max(b$cpi_yoy))
a <- 2 * m / (c1 - c0)                                   # cpi -> left-axis units
to_l <- function(x) -m + (x - c0) * a
to_r <- function(y) (y + m) / a + c0
LP <- "Net inflationary momentum (ISM > 0)"; LN <- "Net disinflationary momentum (ISM < 0)"
LC <- "Headline CPI, y/y (right axis)"
b <- b |> mutate(dir = factor(ifelse(ismi_headline_ar1_k3 > 0, LP, LN), levels = c(LP, LN)), cpi_l = to_l(cpi_yoy))
T3 <- as.Date("2025-11-01")     # 3% point target announced 12 Nov 2025; 3-6% range before
p <- ggplot(b, aes(date)) +
  annotate("rect", xmin = start - 15, xmax = T3, ymin = to_l(3), ymax = to_l(6), fill = GOLD, alpha = 0.13) +
  annotate("segment", x = T3, xend = max(b$date) + 15, y = to_l(3), yend = to_l(3), colour = "grey35", linetype = "dashed", linewidth = 0.45) +
  geom_col(aes(y = ismi_headline_ar1_k3, fill = dir), width = 25) +
  geom_hline(yintercept = 0, colour = "grey40", linewidth = 0.3) +
  geom_line(aes(y = cpi_l, colour = LC), linewidth = 0.8) +
  annotate("text", x = start, y = to_l(6), label = "3-6% target range", hjust = 0, vjust = -0.5, size = 2.3, colour = "grey30") +
  annotate("text", x = T3, y = to_l(3), label = "3% target", hjust = 0, vjust = 1.6, size = 2.3, colour = "grey30") +
  scale_fill_manual(values = setNames(c(ORANGE, BLUE), c(LP, LN))) +
  scale_colour_manual(values = setNames(NAVY, LC)) +
  scale_y_continuous(labels = percent_format(accuracy = 1), limits = c(-m, m),
                     name = "ISM: net share of CPI basket (left axis)",
                     sec.axis = sec_axis(~ to_r(.), name = "CPI inflation, y/y (%)", breaks = seq(c0, c1, 1))) + xdate +
  labs(x = NULL) + th() + guides(fill = guide_legend(order = 1), colour = guide_legend(order = 2))
save(p, "hero_ism_cpi", 180, 85)

# b. components --------------------------------------------------------------
SP <- "Share with positive momentum"; SN <- "Share with negative momentum"
comp <- b |> select(date, p = ismi_headline_positive_ar1_k3, n = ismi_headline_negative_ar1_k3) |>
  pivot_longer(-date, names_to = "s", values_to = "v") |> mutate(s = factor(ifelse(s == "p", SP, SN), levels = c(SP, SN)))
cc <- setNames(c(ORANGE, BLUE), c(SP, SN))
p <- ggplot(comp, aes(date, v, colour = s)) +
  geom_line(linewidth = 0.7) + scale_colour_manual(values = cc) +
  scale_y_continuous(labels = percent_format(accuracy = 1), name = "Share of CPI basket", expand = expansion(mult = c(0, 0.05))) +
  scale_x_date(breaks = seq(as.Date("2019-01-01"), max(b$date), by = "2 years"), date_labels = "%Y", limits = range(b$date), expand = expansion(mult = c(0.01, 0.01))) + labs(x = NULL) + th() +
  guides(colour = guide_legend(nrow = 2))
save(p, "components", 88, 58)

# c. heatmap -----------------------------------------------------------------
grp <- c(headline = "Headline", core = "Core", goods = "Goods", services = "Services ex housing", housing = "Housing",
         coregoods = "Core goods", administered = "Administered", market = "Market")
ncat <- read_csv("outputs/sa_groups.csv", show_col_types = FALSE)
grp[] <- sprintf("%s (%d)", grp, ncat$n_categories[match(names(grp), ncat$group)])   # categories behind each row
last24 <- tail(sort(unique(d$date)), 24)
xl <- format(last24, "%b\n%y")
h <- d |> filter(date %in% last24) |>
  select(date, all_of(paste0("ismi_", names(grp), "_ar1_k3"))) |>
  pivot_longer(-date, names_to = "g", values_to = "v") |>
  mutate(g = factor(grp[sub("ismi_(.*)_ar1_k3", "\\1", g)], levels = rev(grp)), x = factor(format(date, "%b\n%y"), levels = xl))
lim <- max(abs(h$v), na.rm = TRUE)
p <- ggplot(h, aes(x, g, fill = v)) + geom_tile(colour = "white", linewidth = 0.4) +
  geom_text(aes(label = ifelse(is.na(v), "", sprintf("%.0f%%", v * 100))), size = 1.9, colour = "black") +
  scale_fill_gradientn(colours = DIV3, limits = c(-lim, lim), labels = percent_format(accuracy = 1), na.value = "grey90",
                       name = NULL, guide = guide_colourbar(barwidth = unit(45, "mm"), barheight = unit(2.2, "mm"))) +
  scale_x_discrete(breaks = xl[seq(1, 24, 2)]) +
  labs(x = NULL, y = NULL) + th() +
  theme(panel.grid.major.y = element_blank(), axis.text.x = element_text(size = BS - 1, lineheight = 0.85))
save(p, "heatmap", 180, 56)

# d. drivers -----------------------------------------------------------------
lm <- max(cs$date)
dr <- cs |> filter(date == lm, state != 0) |> arrange(desc(share))
n_drop <- max(nrow(dr) - 12, 0); dr <- head(dr, 12)
dr <- dr |> mutate(label = factor(label, levels = rev(label)), st = factor(ifelse(state > 0, "Positive", "Negative"), levels = c("Positive", "Negative")))
p <- ggplot(dr, aes(share, label, fill = st)) + geom_col(width = 0.7) +
  scale_fill_manual(values = c("Positive" = ORANGE, "Negative" = BLUE), guide = "none") +
  scale_x_continuous(labels = percent_format(accuracy = 1), name = "Share of CPI basket",
                     expand = expansion(mult = c(0, 0.05))) +
  labs(y = NULL, caption = if (n_drop > 0) sprintf("%d smaller %s with a signal not shown.", n_drop, if (n_drop == 1) "category" else "categories")) + th() +
  theme(panel.grid.major.y = element_blank(), panel.grid.major.x = element_line(colour = "grey"),
        plot.caption = element_text(size = BS - 1.5, colour = "grey40", hjust = 0), plot.caption.position = "plot")
save(p, "drivers", 88, 58)

# e. robustness --------------------------------------------------------------
vs <- c(ar1 = "Baseline", ar3 = "3 months of memory", ar12 = "12 months of memory",
        ar1_noseas = "No seasonal adjustment", ar1_flatsigned = "Paper's sign rule", ar1_short = "5-year window")
r <- d |> select(date, all_of(paste0("ismi_headline_", names(vs), "_k3"))) |> pivot_longer(-date, names_to = "v", values_to = "val") |>
  mutate(v = factor(vs[sub("ismi_headline_(.*)_k3", "\\1", v)], levels = vs)) |> filter(!is.na(val))
p <- ggplot(r, aes(date, val, colour = v, linewidth = v, linetype = v)) +
  geom_hline(yintercept = 0, colour = "grey40", linewidth = 0.3) + geom_line() +
  scale_colour_manual(values = setNames(c(NAVY, ORANGE, LBLUE, MAROON, "grey50", GOLD), vs)) +
  scale_linewidth_manual(values = setNames(c(1.2, 0.5, 0.5, 0.6, 0.6, 0.6), vs)) +
  scale_linetype_manual(values = setNames(c("solid", "solid", "solid", "dashed", "dotted", "solid"), vs)) +
  scale_y_continuous(labels = percent_format(accuracy = 1), name = "ISM (net share of basket)") +
  scale_x_date(date_breaks = "2 years", date_labels = "%Y") + labs(x = NULL) + th() +
  guides(colour = guide_legend(ncol = 2), linewidth = guide_legend(ncol = 2), linetype = guide_legend(ncol = 2)) +
  theme(legend.key.width = unit(0.7, "cm"), legend.text = element_text(size = BS - 1.2))
save(p, "robustness", 88, 65)
cat("done\n")
