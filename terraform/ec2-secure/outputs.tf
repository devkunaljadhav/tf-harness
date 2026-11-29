output "instance_id" {
  description = "ID of the provisioned EC2 instance"
  value       = aws_instance.demo.id
}

output "private_ip" {
  description = "Private IPv4 address of the EC2 instance"
  value       = aws_instance.demo.private_ip
}

output "security_group_id" {
  description = "ID of the EC2 security group"
  value       = aws_security_group.demo_sg.id
}
