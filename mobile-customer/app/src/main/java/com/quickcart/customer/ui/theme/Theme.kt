package com.quickcart.customer.ui.theme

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

/** Bright quick-commerce palette — lime energy + coral accent. */
object CustomerColors {
    val Ink = Color(0xFF1A2332)
    val Lime = Color(0xFF7CB518)
    val LimeBright = Color(0xFFB8E986)
    val Coral = Color(0xFFFF6B4A)
    val CoralSoft = Color(0xFFFFE8E2)
    val Bg = Color(0xFFFFFDF8)
    val Surface = Color(0xFFFFFFFF)
    val Muted = Color(0xFF5C6B7A)
    val Success = Color(0xFF2E9B5E)
    val Danger = Color(0xFFD92D20)
}

private val ColorScheme = lightColorScheme(
    primary = CustomerColors.Lime,
    onPrimary = Color.White,
    primaryContainer = CustomerColors.LimeBright,
    onPrimaryContainer = CustomerColors.Ink,
    secondary = CustomerColors.Coral,
    onSecondary = Color.White,
    secondaryContainer = CustomerColors.CoralSoft,
    onSecondaryContainer = CustomerColors.Ink,
    background = CustomerColors.Bg,
    onBackground = CustomerColors.Ink,
    surface = CustomerColors.Surface,
    onSurface = CustomerColors.Ink,
    onSurfaceVariant = CustomerColors.Muted,
    error = CustomerColors.Danger,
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
    bodyLarge = TextStyle(fontFamily = FontFamily.SansSerif, fontSize = 16.sp, lineHeight = 22.sp),
    bodyMedium = TextStyle(fontFamily = FontFamily.SansSerif, fontSize = 14.sp, lineHeight = 20.sp),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 15.sp,
    ),
)

private val AppShapes = Shapes(
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(18.dp),
)

@Composable
fun QuickCartCustomerTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = ColorScheme,
        typography = AppTypography,
        shapes = AppShapes,
        content = content,
    )
}