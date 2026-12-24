<?php
/**
 * Plugin Name: 2027 Connector
 * Description: ربط 2027 Agent Hub مع WordPress عبر REST API وصلاحيات المستخدم.
 * Version: 1.0.0
 * Requires PHP: 7.4
 * Author: 2027 Agent Hub
 * Text Domain: connector-2027
 */
defined('ABSPATH') || exit;

add_action('rest_api_init', function () {
    register_rest_route('agent2027/v1', '/status', [
        'methods' => 'GET',
        'permission_callback' => function () { return current_user_can('read'); },
        'callback' => function () {
            $user = wp_get_current_user();
            return rest_ensure_response([
                'connected' => true, 'site' => get_bloginfo('name'),
                'url' => home_url('/'), 'wp_version' => get_bloginfo('version'),
                'user' => $user->user_login, 'roles' => $user->roles,
                'capabilities' => [
                    'edit_posts' => current_user_can('edit_posts'),
                    'publish_posts' => current_user_can('publish_posts'),
                    'edit_pages' => current_user_can('edit_pages'),
                    'upload_files' => current_user_can('upload_files'),
                    'manage_options' => current_user_can('manage_options'),
                    'install_plugins' => current_user_can('install_plugins'),
                    'edit_users' => current_user_can('edit_users'),
                ],
            ]);
        },
    ]);
    register_rest_route('agent2027/v1', '/seo', [
        'methods' => 'GET',
        'permission_callback' => function () { return current_user_can('edit_posts'); },
        'callback' => function (WP_REST_Request $request) {
            $limit = min(50, max(1, absint($request->get_param('limit') ?: 20)));
            $posts = get_posts(['post_type' => ['post', 'page'], 'post_status' => ['publish', 'draft'], 'posts_per_page' => $limit]);
            $out = [];
            foreach ($posts as $post) {
                $description = get_post_meta($post->ID, '_yoast_wpseo_metadesc', true);
                if (!$description) $description = get_post_meta($post->ID, 'rank_math_description', true);
                $out[] = [
                    'id' => $post->ID, 'type' => $post->post_type,
                    'status' => $post->post_status, 'title' => get_the_title($post),
                    'url' => get_permalink($post), 'meta_description' => $description,
                    'featured_image' => has_post_thumbnail($post->ID),
                    'modified_gmt' => $post->post_modified_gmt,
                ];
            }
            return rest_ensure_response(['items' => $out, 'count' => count($out)]);
        },
    ]);
});
add_action('admin_menu', function () {
    add_management_page('2027 Connector', '2027 Connector', 'manage_options', 'connector-2027', function () {
        if (!current_user_can('manage_options')) return;
        echo '<div class="wrap"><h1>2027 Connector</h1>';
        echo '<p>الربط عبر WordPress Application Passwords مع حساب له الصلاحيات المطلوبة. لا تخزن الإضافة كلمات مرور المستخدمين.</p>';
        echo '<p>نقطة التحقق: <code>' . esc_html(rest_url('agent2027/v1/status')) . '</code></p>';
        echo '<p>إنشاء كلمة مرور تطبيق: <a href="' . esc_url(admin_url('profile.php#application-passwords-section')) . '">الملف الشخصي</a>.</p></div>';
    });
});
