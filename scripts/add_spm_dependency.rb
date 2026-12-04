#!/usr/bin/env ruby
# frozen_string_literal: true

# Add the RixEngineAds Swift Package product to an Xcode project target.
#
# Usage:
#   ruby add_spm_dependency.rb --project App.xcodeproj --target App
#   ruby add_spm_dependency.rb --project App.xcodeproj --target App --dry-run
#
# Requires the `xcodeproj` gem (bundled with CocoaPods): ruby -e "require 'xcodeproj'"

require 'optparse'
require 'fileutils'
require 'time'

begin
  require 'xcodeproj'
rescue LoadError
  warn 'error: 缺少 xcodeproj gem。先安装 CocoaPods，或执行: gem install xcodeproj'
  exit 2
end

DEFAULT_URL = 'https://github.com/rixenginesdk/RixEngine-iOS-SDK.git'
DEFAULT_PRODUCT = 'RixEngineAds'

options = {
  url: DEFAULT_URL,
  product: DEFAULT_PRODUCT,
  version: '2.3.0',
  dry_run: false,
  backup: true
}

OptionParser.new do |opts|
  opts.banner = 'Usage: ruby add_spm_dependency.rb --project <App.xcodeproj> --target <Target> [options]'
  opts.on('--project PATH', 'Path to .xcodeproj') { |v| options[:project] = v }
  opts.on('--target NAME', 'App target name (default: all application targets)') { |v| options[:target] = v }
  opts.on('--url URL', "Package URL (default: #{DEFAULT_URL})") { |v| options[:url] = v }
  opts.on('--product NAME', "Product name (default: #{DEFAULT_PRODUCT})") { |v| options[:product] = v }
  opts.on('--version VERSION', 'Minimum version for upToNextMajor (default: 2.3.0)') { |v| options[:version] = v }
  opts.on('--dry-run', 'Print actions without writing') { options[:dry_run] = true }
  opts.on('--no-backup', 'Do not create project.pbxproj.bak-*') { options[:backup] = false }
  opts.on('-h', '--help', 'Show help') { puts opts; exit 0 }
end.parse!

abort 'error: 缺少 --project' unless options[:project]

project_path = File.expand_path(options[:project])
unless File.directory?(project_path) && project_path.end_with?('.xcodeproj')
  abort "error: 不是 .xcodeproj: #{project_path}"
end

pbx_path = File.join(project_path, 'project.pbxproj')
unless File.file?(pbx_path)
  abort "error: 找不到 #{pbx_path}"
end

begin
  project = Xcodeproj::Project.open(project_path)
rescue StandardError => e
  warn "error: 打开工程失败（可能是 Xcode 16 新格式需升级 xcodeproj gem）: #{e.message}"
  warn '请升级 gem: gem install xcodeproj，或按 references/integration-methods.md 第 2.3 节在 Xcode UI 中添加 SPM 包。'
  exit 2
end

targets = if options[:target]
            project.targets.select { |t| t.name.casecmp(options[:target]).zero? }
          else
            project.targets.select { |t| t.product_type.to_s.include?('application') }
          end

if targets.empty?
  abort "error: 找不到 target #{options[:target] || '(application targets)'}. 可用: #{project.targets.map(&:name).join(', ')}"
end

normalized_url = options[:url].sub(/\.git\z/, '').sub(%r{/\z}, '')
actions = []

# 0. If any selected target already has the product (local package / existing remote),
# reuse its package and do not add a second package reference.
existing_product = targets.flat_map(&:package_product_dependencies).find do |dep|
  dep.product_name == options[:product] && dep.package
end

# 1. Package reference (project-level).
package_ref = existing_product&.package
if package_ref
  actions << "reuse existing package for #{options[:product]} (#{package_ref.repositoryURL rescue 'local package'})"
end

if package_ref.nil?
  package_ref = (project.root_object.package_references || []).find do |ref|
    raw = if ref.respond_to?(:repositoryURL)
            ref.repositoryURL
          elsif ref.respond_to?(:repository_url)
            ref.repository_url
          else
            nil
          end
    next false unless raw

    raw.to_s.sub(/\.git\z/, '').sub(%r{/\z}, '') == normalized_url
  end
end

if !package_ref
  actions << "add package reference #{options[:url]} (#{options[:version]})"
  unless options[:dry_run]
    package_ref = project.new(Xcodeproj::Project::Object::XCRemoteSwiftPackageReference)
    package_ref.repositoryURL = options[:url]
    package_ref.requirement = {
      'kind' => 'upToNextMajorVersion',
      'minimumVersion' => options[:version]
    }
    project.root_object.package_references ||= []
    project.root_object.package_references << package_ref
  end
elsif existing_product.nil?
  actions << "reuse existing package reference #{options[:url]}"
end

targets.each do |target|
  next if options[:dry_run] && package_ref.nil?

  # 2. Product dependency (target-level).
  product = target.package_product_dependencies.find do |dep|
    dep.product_name == options[:product] && dep.package == package_ref
  end

  unless product
    actions << "[#{target.name}] add product dependency #{options[:product]}"
    unless options[:dry_run]
      product = project.new(Xcodeproj::Project::Object::XCSwiftPackageProductDependency)
      product.product_name = options[:product]
      product.package = package_ref
      target.package_product_dependencies << product
    end
  else
    actions << "[#{target.name}] reuse product dependency #{options[:product]}"
  end

  next if options[:dry_run]

  # 3. Link the product in Frameworks phase (Xcode usually adds this, but be explicit).
  already_linked = target.frameworks_build_phase.files.any? do |bf|
    bf.respond_to?(:product_ref) && bf.product_ref == product
  end
  unless already_linked
    actions << "[#{target.name}] link #{options[:product]} in Frameworks"
    build_file = project.new(Xcodeproj::Project::Object::PBXBuildFile)
    build_file.product_ref = product
    target.frameworks_build_phase.files << build_file
  end
end

puts "project: #{project_path}"
actions.each { |a| puts "- #{a}" }

if options[:dry_run]
  puts 'dry-run: 未写入工程'
  exit 0
end

if options[:backup]
  backup = "#{pbx_path}.bak-#{Time.now.strftime('%Y%m%d%H%M%S')}"
  FileUtils.cp(pbx_path, backup)
  puts "backup: #{backup}"
end

project.save
puts 'saved. 下一步: xcodebuild -project <App>.xcodeproj -scheme <Scheme> -resolvePackageDependencies'
