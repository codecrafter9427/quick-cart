package com.quickcart.delivery.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** High-contrast ops palette for outdoor / glove-friendly partner UI. */
object DeliveryColors {
    val Ink = Color(0xFF0A1628)
    val Accent = Color(0xFF0D5C4B)
    val AccentBright = Color(0xFF14A37D)
    val Bg = Color(0xFFF2F5F8)
    val Surface = Color(0xFFFFFFFF)
    val Muted = Color(0xFF4A5D73)
    val Warn = Color(0xFFC56B00)
    val Danger = Color(0xFFB42318)
    val Info = Color(0xFF1B4F8C)
}

private val ColorScheme = lightColorScheme(
    primary = DeliveryColors.Accent,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD5F5EB),
    onPrimaryContainer = DeliveryColors.Accent,
    secondary = DeliveryColors.AccentBright,
    onSecondary = Color.White,
    background = DeliveryColors.Bg,
    onBackground = DeliveryColors.Ink,
    surface = DeliveryColors.Surface,
    onSurface = DeliveryColors.Ink,
    onSurfaceVariant = DeliveryColors.Muted,
    error = DeliveryColors.Danger,
    onError = Color.White,
)

private val AppTypography = Typography(
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 28.sp,
        lineHeight = 34.sp,
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 22.sp,
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 18.sp,
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontSize = 17.sp,
        lineHeight = 24.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontSize = 15.sp,
        lineHeight = 21.sp,
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 16.sp,
    ),
)

private val AppShapes = Shapes(
    medium = RoundedCornerShape(10.dp),
    large = RoundedCornerShape(14.dp),
)

@Composable
fun QuickCartDeliveryTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = ColorScheme,
        typography = AppTypography,
        shapes = AppShapes,
        content = content,
    )
}