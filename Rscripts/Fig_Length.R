library(ggplot2)
library(here)
library(patchwork)

FONT <- "Times New Roman"

df <- read.csv(here("Data/Kiln_Length.csv"), fileEncoding = "UTF-8")

kiln_theme <- theme_bw() +
    theme(text = element_text(family = FONT),
        plot.title = element_text(hjust = 0.5, size = 12, face = 'bold'),
        axis.title.x = element_text(size = 12, colour = "black", face = 'bold'),
        axis.title.y = element_text(size = 12, colour = "black", face = 'bold'),
        axis.text = element_text(size = 10, colour = "black"),
        panel.grid.minor = element_blank())

# no regression equation or R²: four deterministic computed values, the fitted line alone shows the relation

########## 3. Fuel vs ware chamber length ##########
p3 <- ggplot(df, aes(x = length_m, y = fuel_kg)) +
    # - no confidence band: regression of four deterministic computed values, not uncertainty of a prediction
    # - fullrange: regression line extended to the axis limits (default: data range only)
    geom_smooth(method = "lm", formula = y ~ x, se = FALSE, fullrange = TRUE,
                colour = "red", linewidth = 0.7) +
    geom_point(colour = "black", size = 2.6) +
    scale_x_continuous(breaks = df$length_m, limits = c(2.0, 9.0)) +
    scale_y_continuous(labels = function(v) format(v, big.mark = ",")) +
    xlab("Ware chamber length (m)") +
    ylab("Fuel consumed (kg)") +
    kiln_theme
ggsave(here("Results/figures/graphs/Scatter(Fuel_by_length).tiff"), p3, dpi = 300, width = 5, height = 5, units = 'in', bg = "white", compression = "lzw")
ggsave(here("Results/figures/graphs/Scatter(Fuel_by_length).jpeg"), p3, dpi = 300, width = 5, height = 5, units = 'in', bg = "white", quality = 95)

########## 4. Front-to-back temperature difference vs length ##########
p4 <- ggplot(df, aes(x = length_m, y = spread_C)) +
    # - no confidence band: regression of four deterministic computed values, not uncertainty of a prediction
    # - fullrange: regression line extended to the axis limits (default: data range only)
    geom_smooth(method = "lm", formula = y ~ x, se = FALSE, fullrange = TRUE,
                colour = "red", linewidth = 0.7) +
    geom_point(colour = "black", size = 2.6) +
    scale_x_continuous(breaks = df$length_m, limits = c(2.0, 9.0)) +
    xlab("Ware chamber length (m)") +
    ylab(expression(bold(paste("Front-to-back temperature difference (", degree, "C)")))) +
    kiln_theme
ggsave(here("Results/figures/graphs/Scatter(Spread_by_length).tiff"), p4, dpi = 300, width = 5, height = 5, units = 'in', bg = "white", compression = "lzw")
ggsave(here("Results/figures/graphs/Scatter(Spread_by_length).jpeg"), p4, dpi = 300, width = 5, height = 5, units = 'in', bg = "white", quality = 95)

# ########## 3 x 4 ##########
# figure at the PLOS maximum width 7.5 in, 600 dpi
fig <- p3 + p4 + plot_annotation(tag_levels = "a", tag_prefix = "(", tag_suffix = ")") &
    theme(plot.tag = element_text(family = FONT, size = 13, face = "bold"))
ggsave(here("Results/figures/graphs/Fig_Length.tiff"), fig, dpi = 600, width = 7.5, height = 4, units = 'in', bg = "white", compression = "lzw")
ggsave(here("Results/figures/graphs/Fig_Length.jpeg"), fig, dpi = 600, width = 7.5, height = 4, units = 'in', bg = "white", quality = 95)
