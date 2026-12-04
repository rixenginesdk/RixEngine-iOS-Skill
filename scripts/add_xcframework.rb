#!/usr/bin/env ruby
# frozen_string_literal: true

# Add AlxAds.xcframework to an Xcode target with Embed & Sign.
#
# Usage:
#   ruby add_xcframework.rb --project App.xcodeproj --target App \
#     --framework /path/to/RixEngine-iOS-SDK/Sources/AlxAds.xcframework
#
# Requires the `xcodeproj` gem (bundled with CocoaPods).

require 'optparse'
require 'fileutils'
require 'pathname'
require 'time'

begin
  require 'xcodeproj'
rescue LoadError
  warn 'error: 缺少 xcodeproj gem。先安装 CocoaPods，或执行: gem install xcodeproj'
  exit 2
end

options = {
  dest: nil,
  objc: false,
  force: false,
  dry_run: false,
  backup: true
}

OptionParser.new do |opts|
  opts.banner = 'Usage: ruby add_xcframework.rb --project <App.xcodeproj> --target <Target> --framework <AlxAds.xcframework> [options]'
  opts.on('--project PATH', 'Path to .xcodeproj') { |v| options[:project] = v }
  opts.on('--target NAME', 'App target name (default: all application targets)') { |v| options[:target] = v }
  opts.on('--framework PATH', 'Path to AlxAds.xcframework') { |v| options[:framework] = v }
  opts.on('--dest DIR', 'Destination directory inside the project (default: <project>/Frameworks)') { |v| options[:dest] = v }
  opts.on('--objc', 'Add -ObjC to OTHER_LDFLAGS') { options[:objc] = true }
  opts.on('--force', 'Overwrite an existing copy of the framework') { options[:force] = true }
  opts.on('--dry-run', 'Print actions without writing') { options[:dry_run] = true }
  opts.on('--no-backup', 'Do not create project.pbxproj.bak-*') { options[:backup] = false }
  opts.on('-h', '--help', 'Show help') { puts opts; exit 0 }
end.parse!

abort 'error: 缺少 --project' unless options[:project]
abort 'error: 缺少 --framework' unless options[:framework]

project_path = File.expand_path(options[:project])
unless File.directory?(project_path) && project_path.end_with?('.xcodeproj')
  abort "error: 不是 .xcodeproj: #{project_path}"
end

framework_src = File.expand_path(options[:framework])
unless File.exist?(framework_src)
  abort "error: 找不到 framework: #{framework_src}"
end

project_dir = File.dirname(project_path)
pbx_path = File.join(project_path, 'project.pbxproj')
begin
  project = Xcodeproj::Project.open(project_path)
rescue StandardError => e
  warn "error: 打开工程失败（可能是 Xcode 16 新格式需升级 xcodeproj gem）: #{e.message}"
  warn '请升级 gem: gem install xcodeproj，或按 references/integration-methods.md 第 3.3 节在 Xcode UI 中添加 xcframework。'
  exit 2
end

targets = if options[:target]
            project.targets.select { |t| t.name.casecmp(options[:target]).zero? }
          else
            project.targets.select { |t| t.product_type.to_s.include?('application') }
          end
abort "error: 找不到 target. 可用: #{project.targets.map(&:name).join(', ')}" if targets.empty?

dest_dir = if options[:dest]
             File.expand_path(options[:dest])
           else
             File.join(project_dir, 'Frameworks')
           end
dest = File.join(dest_dir, File.basename(framework_src))

actions = []
if File.expand_path(dest) == framework_src
  actions << "use framework in place"
elsif File.exist?(dest) && !options[:force]
  actions << "reuse existing copy #{dest} (use --force to overwrite)"
else
  actions << "copy #{framework_src} -> #{dest}"
end

rel_path = Pathname.new(dest).relative_path_from(Pathname.new(project_dir)).to_s

project_file = project.files.find do |f|
  f.path == rel_path || (f.path && File.expand_path(File.join(project_dir, f.path)) == File.expand_path(dest))
end

unless project_file
  actions << "add file reference #{rel_path}"
  unless options[:dry_run]
    project_file = project.frameworks_group.new_file(rel_path)
    project_file.name = File.basename(framework_src)
  end
end

targets.each do |target|
  linked = project_file && target.frameworks_build_phase.files.any? do |bf|
    bf.respond_to?(:file_ref) && bf.file_ref == project_file
  end
  unless linked
    actions << "[#{target.name}] link in Frameworks"
    target.frameworks_build_phase.add_file_reference(project_file) unless options[:dry_run]
  end

  embed_phase = target.copy_files_build_phases.find { |ph| ph.name == 'Embed Frameworks' } ||
                target.copy_files_build_phases.find { |ph| ph.dst_subfolder_spec.to_s == '10' }
  unless embed_phase
    actions << "[#{target.name}] create Embed Frameworks phase"
    unless options[:dry_run]
      embed_phase = target.new_copy_files_build_phase('Embed Frameworks')
      embed_phase.dst_subfolder_spec = '10'
    end
  end
  embed_phase.dst_subfolder_spec = '10' if embed_phase && !options[:dry_run] && embed_phase.respond_to?(:dst_subfolder_spec=)

  embed_build_file = embed_phase && project_file && embed_phase.files.find do |bf|
    bf.respond_to?(:file_ref) && bf.file_ref == project_file
  end
  unless embed_build_file
    actions << "[#{target.name}] add to Embed Frameworks (CodeSignOnCopy)"
    unless options[:dry_run]
      embed_build_file = embed_phase.add_file_reference(project_file)
      embed_build_file.settings = { 'ATTRIBUTES' => ['CodeSignOnCopy', 'RemoveHeadersOnCopy'] }
    end
  end

  next unless options[:objc]

  target.build_configurations.each do |config|
    current = config.build_settings['OTHER_LDFLAGS']
    if current.nil?
      actions << "[#{target.name}/#{config.name}] set OTHER_LDFLAGS = $(inherited) -ObjC"
      config.build_settings['OTHER_LDFLAGS'] = ['$(inherited)', '-ObjC'] unless options[:dry_run]
    elsif current.is_a?(Array)
      unless current.include?('-ObjC')
        actions << "[#{target.name}/#{config.name}] append -ObjC"
        current << '-ObjC' unless options[:dry_run]
      end
    else
      unless current.to_s.include?('-ObjC')
        actions << "[#{target.name}/#{config.name}] append -ObjC"
        config.build_settings['OTHER_LDFLAGS'] = "#{current} -ObjC" unless options[:dry_run]
      end
    end
  end
end

puts "project: #{project_path}"
puts "framework: #{framework_src}"
actions.each { |a| puts "- #{a}" }

if options[:dry_run]
  puts 'dry-run: 未复制文件、未写入工程'
  exit 0
end

if File.expand_path(dest) != framework_src
  if !File.exist?(dest) || options[:force]
    FileUtils.mkdir_p(dest_dir)
    FileUtils.rm_rf(dest)
    FileUtils.cp_r(framework_src, dest)
    puts "copied: #{dest}"
  else
    puts "reused: #{dest}"
  end
end

if actions.empty?
  puts 'no changes'
  exit 0
end

if options[:backup]
  backup = "#{pbx_path}.bak-#{Time.now.strftime('%Y%m%d%H%M%S')}"
  FileUtils.cp(pbx_path, backup)
  puts "backup: #{backup}"
end

project.save
puts 'saved. 检查 Target → General → Frameworks 中 AlxAds.xcframework 为 Embed & Sign。'
