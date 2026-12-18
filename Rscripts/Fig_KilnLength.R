# Ware chamber length of the pottery kilns of Hanseong period Baekje in the central region (Fig 5)
# - data: Yun, Ju and Song 2024, Journal of the Korean Archaeological Society 2024(2): 221–254,
#   Table 2 (kiln size, length and width, m) -> Data/yun2024_table2_kilns.csv (all 69 kilns as listed)
# - lengths are ware chamber lengths (text p. 228 and Figs 4 and 7 of that article)
# - 46 kilns with both length and width; Wonju Manjong-ri kiln 4 (values in parentheses, remaining dimensions)
#   excluded -> 45 kilns in one box
#   Rscript Rscripts/Fig_KilnLength.R      (called by Rscripts/make_figures.sh graphs)
library(ggplot2)
library(here)

FONT <- "Times New Roman"
OUT <- here("Results/figures/kiln_length")
dir.create(OUT, showWarnings = FALSE, recursive = TRUE)

d <- read.csv(here("Data/yun2024_table2_kilns.csv"), fileEncoding = "UTF-8", stringsAsFactors = FALSE)
k <- d[!is.na(d$length_m) & !is.na(d$width_m) & d$note == "", ]

x <- k$length_m
g <- data.frame(group = sprintf("n = %d", length(x)), length_m = x)

# summary values (numbers given in the article)
s <- data.frame(n = length(x), min = min(x), q1 = unname(quantile(x, .25)), median = median(x),
                q3 = unname(quantile(x, .75)), max = max(x), mean = mean(x),
                n_2.5_6.5 = sum(x >= 2.5 & x <= 6.5), n_4.5_6.5 = sum(x >= 4.5 & x <= 6.5))
write.csv(s, file.path(OUT, "Kiln_Length_summary.csv"), row.names = FALSE)
print(s)

# horizontal jitter of the points with one fixed seed
# - geom_jitter draws a new seed at every build, so the TIFF and the JPEG had the points at different places
# - seed = the one the TIFF (first build) received before -> TIFF unchanged, JPEG now the same
# - lengths (y) not jittered (height = 0)
set.seed(1)
JIT <- position_jitter(width = 0.10, height = 0, seed = sample.int(.Machine$integer.max, 1L))
p <- ggplot(g, aes(x = group, y = length_m)) +
    geom_boxplot(width = 0.5, outlier.shape = NA, fill = "grey90", linewidth = 0.4) +
    geom_point(position = JIT, size = 1.1, shape = 16, alpha = 0.7) +
    scale_y_continuous(limits = c(0, 8), breaks = 0:8) +
    labs(x = NULL, y = "Ware chamber length (m)") +
    theme_bw() +
    theme(text = element_text(family = FONT),
          axis.title.y = element_text(size = 10, colour = "black", face = "bold"),
          axis.text = element_text(size = 9, colour = "black"),
          panel.grid.minor = element_blank(),
          panel.grid.major.x = element_blank())

W <- 2.5; H <- 3.0
ggsave(file.path(OUT, "Kiln_Length.tiff"), p, width = W, height = H, units = "in", dpi = 600,
       compression = "lzw", device = "tiff", type = "cairo")
ggsave(file.path(OUT, "Kiln_Length.jpeg"), p, width = W, height = H, units = "in", dpi = 600,
       quality = 95, device = "jpeg", type = "cairo")
